import { useId, useLayoutEffect, useState } from 'react';
import { useElementSize } from '../../hooks/useElementSize';
import { useVisibleAnimation } from '../../hooks/useVisibleAnimation';
import { motion, useReducedMotion } from 'motion/react';
import { Link } from 'react-router-dom';
import type { DashboardSnapshot, PipelineExecution } from '../../types/api';
import { Badge } from '../ui/Badge';
import { DataUnavailable } from '../ui/DataUnavailable';

type SnapshotPipeline = DashboardSnapshot['data']['pipeline'];

interface ArchitectureNode {
  id: string;
  service: string;
  responsibility: string;
  inputs: string;
  outputs: string;
  purpose: string;
  decisions: string;
  plane?: 'control';
}

const DATA_NODES: ArchitectureNode[] = [
  {
    id: 'sources',
    service: 'Data Sources',
    responsibility: 'Acquire sampled flight and reference observations.',
    inputs: 'Provider HTTP APIs and an airport reference CSV.',
    outputs: 'Aircraft positions, selected traces, network statistics, airport reference rows, and optional route enrichment.',
    purpose: 'Capture regional observations and reference context for analytics.',
    decisions: 'ADSB.lol serves regional positions, traces, and network statistics; OurAirports is refreshed on request; AirLabs remains integrated but storage is disabled by default.',
  },
  {
    id: 'producer',
    service: 'Lambda Ingestion · Producer',
    responsibility: 'Collect and meter provider requests for a manually initiated run.',
    inputs: 'Step Functions run identity, region configuration, and provider responses.',
    outputs: 'Raw payloads in S3 staging and small SQS claim-check events.',
    purpose: 'Apply request quotas, pacing, deadlines, and provider-specific collection rules.',
    decisions: 'The producer selects eligible aircraft for bounded trace requests and records partial, skipped, and failed datasets.',
  },
  {
    id: 'sqs',
    service: 'Amazon SQS',
    responsibility: 'Buffer ingestion events between producer and consumer.',
    inputs: 'Events containing S3 object references, checksums, and dataset metadata.',
    outputs: 'Batched messages to the consumer Lambda.',
    purpose: 'Decouple collection from durable Bronze persistence.',
    decisions: 'The queue uses a dead-letter queue and retries; the consumer reports failed batch items for targeted redelivery.',
  },
  {
    id: 'consumer',
    service: 'Lambda Consumer',
    responsibility: 'Validate, verify, and persist staged source payloads.',
    inputs: 'SQS event envelopes and staged S3 objects.',
    outputs: 'Immutable Bronze objects and DynamoDB run/event state.',
    purpose: 'Check schema, byte size, checksums, and record counts before persistence.',
    decisions: 'Conditional writes and event tracking make duplicate delivery idempotent; malformed or failed records are returned for retry.',
  },
  {
    id: 'bronze',
    service: 'S3 · Bronze',
    responsibility: 'Retain source-shaped raw payloads by dataset, date, and run.',
    inputs: 'Verified JSON or CSV payloads from the consumer.',
    outputs: 'Raw data for Athena normalization.',
    purpose: 'Provide a reproducible landing layer and preserve source context.',
    decisions: 'The consumer writes with checksums and create-only semantics; the raw layer remains separate from curated analytics.',
  },
  {
    id: 'silver-processing',
    service: 'Athena · Silver Processing',
    responsibility: 'Normalize Bronze records into typed, validated datasets.',
    inputs: 'Bronze objects and Silver Athena SQL definitions.',
    outputs: 'Silver tables and validation reports.',
    purpose: 'Clean identifiers, timestamps, coordinates, and source-specific records.',
    decisions: 'The active Step Functions path invokes the processing Lambda, which executes Athena SQL; Glue/PySpark is not the active path.',
  },
  {
    id: 'silver',
    service: 'S3 · Silver',
    responsibility: 'Store normalized aircraft, airport, route, trajectory, and network data.',
    inputs: 'Athena CTAS transformations from Bronze.',
    outputs: 'Validated datasets consumed by Gold SQL.',
    purpose: 'Create a consistent analytical input layer with lineage.',
    decisions: 'Silver SQL checks gate later processing; schema and quality reports are persisted with run manifests.',
  },
  {
    id: 'gold-processing',
    service: 'Athena · Gold Processing',
    responsibility: 'Build and validate analytical dimensions and facts.',
    inputs: 'Validated Silver tables and Gold Athena SQL definitions.',
    outputs: 'Seven dimensions, eight facts, table metrics, and validation results.',
    purpose: 'Shape sampled aviation observations for dashboard queries.',
    decisions: 'Gold processing and validation must succeed before snapshot validation and conditional publication.',
  },
  {
    id: 'gold',
    service: 'S3 · Gold',
    responsibility: 'Persist curated analytical tables and execution reports.',
    inputs: 'Athena Gold CTAS results.',
    outputs: 'Versioned Gold tables, metrics, and validation manifests.',
    purpose: 'Provide stable data products for snapshot generation.',
    decisions: 'The publisher reads row-level facts and pinned Silver inputs associated with the validated Gold run, filtering providers before public aggregation.',
  },
  {
    id: 'publisher',
    service: 'Dashboard Publisher',
    responsibility: 'Assemble and validate the dashboard snapshot for one execution.',
    inputs: 'Gold tables plus that execution’s validation and processing manifests.',
    outputs: 'A schema-checked JSON snapshot and publisher query metrics.',
    purpose: 'Precompute shared dashboard data and verify the snapshot contract.',
    decisions: 'Repository configuration requests publication after Gold validation. Deployment settings and successful snapshot publication must be verified separately.',
  },
  {
    id: 'dashboard-storage',
    service: 'Private Dashboard S3',
    responsibility: 'Hold the latest snapshot and execution history privately.',
    inputs: 'Validated publisher output when publication is enabled.',
    outputs: 'A dashboard object read by the API Lambda.',
    purpose: 'Share one precomputed snapshot without per-viewer source queries.',
    decisions: 'The bucket is accessed through IAM-backed services, not directly by public browsers.',
  },
  {
    id: 'api',
    service: 'API Gateway + Lambda',
    responsibility: 'Serve health, latest execution, and dashboard read requests.',
    inputs: 'Public GET requests or Cognito-authorized administrator operations.',
    outputs: 'Typed API responses and dashboard snapshot data.',
    purpose: 'Keep read access separate from protected pipeline controls.',
    decisions: 'Dashboard and latest-execution GET routes are public; starting a run and reading a specific run status require the Cognito authorizer.',
  },
  {
    id: 'dashboard',
    service: 'AERIQ Dashboard',
    responsibility: 'Display aviation analytics and operational pipeline context.',
    inputs: 'Shared TanStack Query cache backed by public API GET routes.',
    outputs: 'Read-only dashboard views for public visitors and additional controls for administrators.',
    purpose: 'Present sampled observations without a provider request per viewer.',
    decisions: 'Snapshot metrics and latest Step Functions execution metadata remain separate unless their execution IDs match.',
  },
];

const CONTROL_NODES: ArchitectureNode[] = [
  {
    id: 'step-functions',
    service: 'AWS Step Functions',
    responsibility: 'Orchestrate the ordered ingestion, reconciliation, processing, validation, and publisher checks.',
    inputs: 'Administrator-authorized start request and execution identity.',
    outputs: 'One state-machine execution and stage-level manifest updates.',
    purpose: 'Gate downstream work on successful upstream validation and record terminal status.',
    decisions: 'The latest public API exposes overall execution status only; a dashboard stage label is historical snapshot metadata, not live stage progression.',
    plane: 'control',
  },
  {
    id: 'dynamodb-lock',
    service: 'DynamoDB · Execution Lock',
    responsibility: 'Prevent overlapping pipeline runs and retain ownership for safe recovery.',
    inputs: 'Step Functions execution identity.',
    outputs: 'Conditional lock acquire, ownership checks, and safe release.',
    purpose: 'Protect shared pipeline state from concurrent manual updates.',
    decisions: 'A separate run-state table tracks event reconciliation; the lock table is not execution progress telemetry.',
    plane: 'control',
  },
  {
    id: 'cognito',
    service: 'Amazon Cognito',
    responsibility: 'Authenticate administrators and issue JWTs for protected API routes.',
    inputs: 'OAuth authorization-code login with PKCE from the dashboard.',
    outputs: 'Access tokens and administrator-group claims.',
    purpose: 'Keep pipeline operations restricted while public dashboard reads remain unauthenticated.',
    decisions: 'The API authorizer validates the JWT; Lambda also checks the configured administrator group.',
    plane: 'control',
  },
  {
    id: 'notifications',
    service: 'Amazon EventBridge → SNS',
    responsibility: 'Notify subscribers when a Step Functions execution reaches a terminal state.',
    inputs: 'Step Functions execution status-change events.',
    outputs: 'Email notifications through the configured SNS subscription.',
    purpose: 'Provide asynchronous operational notices without coupling notification delivery to data processing.',
    decisions: 'EventBridge filters success and failure terminal states, then publishes to SNS; SNS is not in the data path.',
    plane: 'control',
  },
];

const ALL_NODES = [...DATA_NODES, ...CONTROL_NODES];

interface PipelineArchitectureProps {
  latestExecution?: PipelineExecution;
  snapshotPipeline?: SnapshotPipeline;
  compact?: boolean;
}

export function PipelineArchitecture({
  compact = false,
  latestExecution,
  snapshotPipeline,
}: PipelineArchitectureProps) {
  const [selectedId, setSelectedId] = useState('sources');
  const selected = ALL_NODES.find((node) => node.id === selectedId) ?? DATA_NODES[0];
  const reducedMotion = Boolean(useReducedMotion());
  const isRunning = latestExecution?.status === 'RUNNING';
  const animation = useVisibleAnimation<HTMLDivElement>();
  const route = useElementSize<HTMLOListElement>();
  const flowId = useId();
  const [connections, setConnections] = useState<string[]>([]);
  useLayoutEffect(() => {
    const element = route.ref.current;
    if (!element) return;
    const bounds = element.getBoundingClientRect();
    const markers = [...element.querySelectorAll('.architecture__route-marker')].map((node) => node.getBoundingClientRect());
    setConnections(markers.slice(0, -1).map((point, index) => {
      const next = markers[index + 1];
      return `M ${point.left + point.width / 2 - bounds.left} ${point.bottom - bounds.top} L ${next.left + next.width / 2 - bounds.left} ${next.top - bounds.top}`;
    }));
  }, [route.width, route.height]);

  return (
    <div className={`architecture${compact ? ' architecture--compact' : ''}`} ref={animation.ref}
      data-flow-active={animation.active && !reducedMotion}>
      <div className="architecture__journey">
        <div className="architecture__journey-heading">
          <div>
            <p className="eyebrow">DATA PLANE · OBSERVATION TO DASHBOARD</p>
            <h3>Follow the data flight path</h3>
          </div>
          {isRunning && (
            <Badge className="architecture__activity" tone="accent">
              <span aria-hidden="true" className="architecture__activity-dot" />
              Overall execution active
            </Badge>
          )}
        </div>
        <p className="architecture__flow-caption">Illustrative architectural data flow · dots do not indicate actual pipeline stage progress.</p>
        <ol aria-label="AERIQ data pipeline" className="architecture__route" ref={route.ref}>
          {connections.length > 0 && <svg className="architecture__connections" aria-hidden="true" width={route.width} height={route.height}>
            {connections.map((path, index) => <g key={`${flowId}-${index}`}>
              <path d={path} fill="none" stroke="currentColor" strokeWidth="1" />
              {[0, 1, 2].map((dot) => <circle key={dot} r="2" className="architecture__flow-dot"
                style={{ offsetPath: `path('${path}')`, animationDelay: `${-dot * 1.6}s` }} />)}
            </g>)}
          </svg>}
          {DATA_NODES.map((node, index) => (
            <li className="architecture__stop" key={node.id}>
              <span aria-hidden="true" className="architecture__route-marker">
                {String(index + 1).padStart(2, '0')}
              </span>
              <button
                aria-pressed={selectedId === node.id}
                className={`architecture__node${selectedId === node.id ? ' architecture__node--selected' : ''}`}
                onClick={() => setSelectedId(node.id)}
                type="button"
              >
                <span className="architecture__node-service">{node.service}</span>
                <span className="architecture__node-summary">{node.responsibility}</span>
              </button>
            </li>
          ))}
        </ol>
        <div className="architecture__control-plane">
          <p className="eyebrow">CONTROL PLANE · ORCHESTRATION, ACCESS & NOTIFICATION</p>
          <div aria-label="Control plane relationships" className="architecture__control-links">
            <div><strong>Step Functions</strong><span>····→</span><span>Producer · Consumer · Processing · Publisher</span></div>
            <div><strong>DynamoDB lock</strong><span>····↔</span><span>Step Functions execution ownership</span></div>
            <div><strong>Cognito</strong><span>····→</span><span>API Gateway JWT authorization</span></div>
            <div><strong>EventBridge</strong><span>····→</span><span>SNS terminal-state notifications</span></div>
          </div>
          <div className="architecture__control-nodes">
            {CONTROL_NODES.map((node) => (
              <button
                aria-pressed={selectedId === node.id}
                className={`architecture__control-node${selectedId === node.id ? ' architecture__control-node--selected' : ''}`}
                key={node.id}
                onClick={() => setSelectedId(node.id)}
                type="button"
              >
                {node.service}
              </button>
            ))}
          </div>
          <p className="architecture__control-note">
            Dashed control links coordinate and authorize the data journey; notifications are event-driven and do not carry pipeline data.
          </p>
        </div>
      </div>

      <motion.aside
        animate={{ opacity: 1, x: 0 }}
        aria-labelledby="architecture-detail-title"
        className="architecture__detail card"
        initial={reducedMotion ? false : { opacity: 0, x: 8 }}
        key={selected.id}
        transition={{ duration: reducedMotion ? 0 : 0.18, ease: 'easeOut' }}
      >
        <p className="eyebrow">{selected.plane === 'control' ? 'CONTROL SERVICE' : 'PIPELINE SERVICE'}</p>
        <h3 id="architecture-detail-title">{selected.service}</h3>
        <p>{selected.responsibility}</p>
        <dl className="architecture__facts">
          <div><dt>Inputs</dt><dd>{selected.inputs}</dd></div>
          <div><dt>Outputs</dt><dd>{selected.outputs}</dd></div>
          <div><dt>Processing purpose</dt><dd>{selected.purpose}</dd></div>
          <div><dt>Architecture decisions</dt><dd>{selected.decisions}</dd></div>
        </dl>
        {compact ? (
          <div className="architecture__metadata">
            <h4>Operational context</h4>
            <p>Current execution metadata and published snapshot metrics are shown separately on <Link to="/pipeline">Pipeline Monitoring</Link>.</p>
          </div>
        ) : (
          <div className="architecture__metadata">
            <h4>Available execution metadata</h4>
            {latestExecution ? (
              <dl>
                <div><dt>Latest API execution</dt><dd>{latestExecution.execution_id ?? 'Unavailable'}</dd></div>
                <div><dt>Overall status</dt><dd>{latestExecution.status}</dd></div>
                <div><dt>Started</dt><dd>{latestExecution.started_at ?? 'Unavailable'}</dd></div>
                <div><dt>Completed</dt><dd>{latestExecution.completed_at ?? 'Unavailable'}</dd></div>
                <div><dt>Duration seconds</dt><dd>{latestExecution.duration_seconds ?? 'Unavailable'}</dd></div>
              </dl>
            ) : (
              <DataUnavailable description="The latest-execution endpoint has not supplied metadata." title="Latest execution unavailable" />
            )}
            {snapshotPipeline && (
            <dl>
              <div><dt>Snapshot publication execution</dt><dd>{snapshotPipeline.execution_id}</dd></div>
              <div><dt>Status recorded at publication</dt><dd>{snapshotPipeline.status_at_publication ?? 'Unavailable'}</dd></div>
              <div><dt>Stage recorded at publication</dt><dd>{snapshotPipeline.stage_at_publication ?? 'Unavailable'}</dd></div>
            </dl>
            )}
          </div>
        )}
      </motion.aside>
    </div>
  );
}
