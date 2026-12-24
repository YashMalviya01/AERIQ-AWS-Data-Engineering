import { useSnapshotClock } from '../lib/snapshotClock';
import { isSnapshotLoading } from '../api/queries';
import { Activity, Clock3, Database, Gauge, RadioTower } from 'lucide-react';
import { useDashboardSnapshot, useLatestPipelineExecution } from '../api/queries';
import { PipelineArchitecture } from '../components/pipeline/PipelineArchitecture';
import { Card } from '../components/ui/Card';
import { DataUnavailable } from '../components/ui/DataUnavailable';
import { ErrorState } from '../components/ui/ErrorState';
import { PageFrame } from '../components/layout/PageFrame';
import { SectionHeader } from '../components/ui/SectionHeader';
import { Badge, type BadgeTone } from '../components/ui/Badge';
import { formatNumber } from '../lib/format';
import { formatSnapshotTimestamp, getSnapshotFreshness } from '../lib/snapshotFormat';
import type { SnapshotRow } from '../types/api';
import { PAGE_ROUTES } from '../config/routes';

const page = PAGE_ROUTES.find((route) => route.path === '/pipeline')!;

function isNumber(value: unknown): value is number {
  return typeof value === 'number' && Number.isFinite(value);
}

function displayNumber(value: unknown, options?: Intl.NumberFormatOptions): string {
  return isNumber(value) ? formatNumber(value, options) : 'Unavailable';
}

function formatDuration(seconds: number | null | undefined): string {
  if (!isNumber(seconds)) return 'Unavailable';
  if (seconds < 60) return `${formatNumber(seconds, { maximumFractionDigits: 1 })} sec`;
  const minutes = Math.floor(seconds / 60);
  const remaining = Math.floor(seconds % 60);
  return remaining ? `${minutes}m ${remaining}s` : `${minutes} min`;
}

function formatBytes(bytes: unknown): string {
  if (!isNumber(bytes)) return 'Unavailable';
  if (bytes < 1024) return `${formatNumber(bytes)} B`;
  const units = ['KB', 'MB', 'GB', 'TB'];
  let value = bytes;
  let unitIndex = -1;
  do {
    value /= 1024;
    unitIndex += 1;
  } while (value >= 1024 && unitIndex < units.length - 1);
  return `${formatNumber(value, { maximumFractionDigits: 2 })} ${units[unitIndex]}`;
}

function statusTone(status: string | undefined): BadgeTone {
  if (status === 'SUCCEEDED') return 'success';
  if (status === 'RUNNING') return 'accent';
  if (status === 'FAILED' || status === 'TIMED_OUT' || status === 'ABORTED') return 'error';
  if (status === 'NOT_STARTED') return 'neutral';
  return 'warning';
}

function Metric({
  icon: Icon,
  label,
  value,
  detail,
}: {
  icon: typeof Activity;
  label: string;
  value: string;
  detail?: string;
}) {
  const quantity = value.match(/^([\d.,]+) (B|KB|MB|GB|TB|sec|min)$/);
  const duration = value.match(/^(\d+)m (\d+)s$/);
  const utc = value.endsWith(' UTC');
  const primary = quantity?.[1] ?? (duration ? `${duration[1]}:${duration[2].padStart(2, '0')}` : utc ? value.slice(0, -4) : value);
  const unit = quantity?.[2] ?? (duration ? 'minutes : seconds' : utc ? 'UTC' : undefined);
  return (
    <Card className="pipeline-metric">
      <div className="pipeline-metric__top">
        <Icon aria-hidden="true" size={20} />
        <span>{label}</span>
      </div>
      <strong>{primary}</strong>
      {unit && <small>{unit}</small>}
      {detail && <small>{detail}</small>}
    </Card>
  );
}

function MetadataList({ rows }: { rows: Array<[string, string]> }) {
  return (
    <dl className="pipeline-metadata">
      {rows.map(([label, value]) => (
        <div key={label}>
          <dt>{label}</dt>
          <dd>{value}</dd>
        </div>
      ))}
    </dl>
  );
}

function SnapshotUnavailable({ query }: { query: ReturnType<typeof useDashboardSnapshot> }) {
  if (isSnapshotLoading(query) || query.data) return null;
  const notReady = Boolean(
    query.error && typeof query.error === 'object' &&
    'code' in query.error && query.error.code === 'DASHBOARD_NOT_READY',
  );
  return notReady ? (
    <DataUnavailable
      description="The API reports no published snapshot. Latest execution metadata remains available independently."
      title="No dashboard snapshot published"
    />
  ) : (
    <ErrorState
      description="Snapshot-based validation, coverage, and publisher metrics are unavailable. Latest execution metadata is shown independently."
      onRetry={() => void query.refetch()}
      title="Snapshot data unavailable"
    />
  );
}

function displayRow(row: SnapshotRow | undefined): Array<[string, string]> {
  if (!row) return [];
  return Object.entries(row).map(([key, value]) => [
    key.replaceAll('_', ' '),
    value === null ? 'Unavailable' : String(value),
  ]);
}

export function PipelineMonitoringPage() {
  const latest = useLatestPipelineExecution();
  const snapshot = useDashboardSnapshot();
  const snapshotNow = useSnapshotClock();
  const execution = latest.data;
  const publishedPipeline = snapshot.data?.data.pipeline;
  const coverage = snapshot.data?.data.overview.coverage;
  const latestDiffersFromSnapshot = Boolean(
    execution?.execution_id &&
    publishedPipeline &&
    execution.execution_id !== publishedPipeline.execution_id,
  );

  return (
    <PageFrame page={page}>
      <div className="pipeline-page">
        <section aria-label="Pipeline mission control" className="pipeline-hero card">
          <div className="pipeline-hero__copy">
            <p className="eyebrow">MISSION CONTROL / DATA OPERATIONS</p>
            <h2>One pipeline. A clear view of every hand-off.</h2>
            <p>
              Inspect the latest orchestrated run, validated Gold output, and the separately published dashboard snapshot.
            </p>
          </div>
          <div aria-label="Latest pipeline status" className="pipeline-hero__status">
            {execution ? (
              <>
                <span>Latest execution</span>
                <Badge tone={statusTone(execution.status)}>{execution.status}</Badge>
              </>
            ) : latest.isPending ? (
              <Badge tone="neutral">CHECKING</Badge>
            ) : (
              <DataUnavailable title="Latest execution unavailable" />
            )}
          </div>
        </section>

        <section aria-labelledby="latest-execution-heading" className="pipeline-section">
          <SectionHeader
            description="Live execution metadata comes from the public pipeline/latest API. No stage progress is inferred."
            id="latest-execution-heading"
            title="Latest execution"
          />
          {Boolean(latest.error && !latest.data) && (
            <ErrorState
              description="The shared latest-execution request did not return valid API data."
              title="Execution status unavailable"
            />
          )}
          {execution && (
            <div className="pipeline-execution-layout">
              <Card className="pipeline-execution-card">
                <div className="pipeline-execution-card__heading">
                  <div>
                    <p className="eyebrow">STEP FUNCTIONS EXECUTION</p>
                    <h3>{execution.execution_id ?? 'Execution ID unavailable'}</h3>
                  </div>
                  <Badge tone={statusTone(execution.status)}>{execution.status}</Badge>
                </div>
                <MetadataList rows={[
                  ['Execution identifier', execution.execution_id ?? 'Unavailable'],
                  ['Started', formatSnapshotTimestamp(execution.started_at)],
                  ['Completed', formatSnapshotTimestamp(execution.completed_at)],
                  ['Duration', formatDuration(execution.duration_seconds)],
                ]} />
                {execution.status === 'RUNNING' && (
                  <p className="pipeline-running-note" role="status">
                    <span aria-hidden="true" className="pipeline-running-note__pulse" />
                    Overall execution is running. Stage-level progress is not exposed by this API.
                  </p>
                )}
              </Card>
              <div aria-label="Latest execution KPIs" className="pipeline-metric-grid">
                <Metric icon={Activity} label="Execution status" value={execution.status} />
                <Metric icon={Clock3} label="Duration" value={formatDuration(execution.duration_seconds)} />
                <Metric icon={RadioTower} label="Execution ID" value={execution.execution_id ?? 'Unavailable'} />
                <Metric icon={Clock3} label="Started at" value={formatSnapshotTimestamp(execution.started_at)} />
                <Metric icon={Clock3} label="Completed at" value={formatSnapshotTimestamp(execution.completed_at)} />
              </div>
            </div>
          )}
        </section>

        {latestDiffersFromSnapshot && (
          <p className="pipeline-id-notice" role="status">
            Latest execution and published snapshot IDs differ. Their status, timing, validation, and publisher metrics are intentionally kept separate.
          </p>
        )}

        <section aria-labelledby="snapshot-heading" className="pipeline-section">
          <SectionHeader
            description="These metrics describe the snapshot’s own historical publication execution, not necessarily the latest pipeline run."
            id="snapshot-heading"
            title="Published snapshot & validation"
          />
          <SnapshotUnavailable query={snapshot} />
          {snapshot.data && publishedPipeline && (
            <>
              <div className="pipeline-snapshot-banner">
                <div>
                  <p className="eyebrow">SNAPSHOT EXECUTION</p>
                  <strong>{publishedPipeline.execution_id}</strong>
                </div>
                <div>
                  <span>Generated</span>
                  <strong>{formatSnapshotTimestamp(snapshot.data.generated_at)}</strong>
                </div>
                <div>
                  <span>Freshness</span>
                  <Badge tone={getSnapshotFreshness(snapshot.data.generated_at, snapshotNow) === 'FRESH' ? 'success' : 'warning'}>
                    {getSnapshotFreshness(snapshot.data.generated_at, snapshotNow)}
                  </Badge>
                </div>
              </div>
              <div aria-label="Snapshot validation metrics" className="pipeline-metric-grid pipeline-metric-grid--snapshot">
                <Metric icon={Gauge} label="Gold tables validated" value={displayNumber(publishedPipeline.tables_validated)} />
                <Metric icon={Activity} label="Data quality checks passed" value={displayNumber(publishedPipeline.checks_passed)} />
                <Metric icon={Activity} label="Data quality checks failed" value={displayNumber(publishedPipeline.checks_failed)} />
                <Metric icon={Database} label="Publisher queries" value={displayNumber(publishedPipeline.publisher_queries)} />
                <Metric icon={Database} label="Publisher bytes scanned" value={formatBytes(publishedPipeline.publisher_bytes_scanned)} />
              </div>
              <div className="pipeline-detail-grid">
                <Card className="pipeline-detail-card">
                  <SectionHeader
                    description="Counts recorded by the Gold processing manifest for this snapshot execution."
                    title="Gold table counts"
                    level={3}
                  />
                  {Object.keys(publishedPipeline.table_counts).length ? (
                    <ul className="pipeline-count-list">
                      {Object.entries(publishedPipeline.table_counts).map(([table, count]) => (
                        <li key={table}><code>{table}</code><strong>{displayNumber(count)}</strong></li>
                      ))}
                    </ul>
                  ) : <DataUnavailable title="Table counts unavailable" />}
                </Card>
                <Card className="pipeline-detail-card">
                  <SectionHeader
                    description="Publisher resolution diagnostics carried in the same snapshot."
                    title="Route resolution"
                    level={3}
                  />
                  {displayRow(publishedPipeline.route_resolution).length ? (
                    <MetadataList rows={displayRow(publishedPipeline.route_resolution)} />
                  ) : <DataUnavailable title="Route resolution statistics unavailable" />}
                </Card>
                <Card className="pipeline-detail-card pipeline-detail-card--wide">
                  <SectionHeader
                    description="Coverage is sampled regional traffic and source snapshots, not global totals."
                    title="Source coverage"
                    level={3}
                  />
                  {coverage ? (
                    <MetadataList rows={[
                      ['Monitored regions', displayNumber(coverage.monitored_regions)],
                      ['Aircraft observations', displayNumber(coverage.aircraft_observation_total)],
                      ['Trajectory points', displayNumber(coverage.trajectory_point_total)],
                      ['Airport catalog entries', displayNumber(coverage.airport_catalog_total)],
                      ['Resolved routes', `${displayNumber(coverage.resolved_route_total)} / ${displayNumber(coverage.route_total)}`],
                      ['Positions in snapshot', displayNumber(coverage.published_positions)],
                    ]} />
                  ) : <DataUnavailable title="Coverage information unavailable" />}
                </Card>
              </div>
            </>
          )}
        </section>

        <section aria-labelledby="architecture-heading" className="pipeline-section">
          <SectionHeader
            description="Select any service to inspect its role, interfaces, design decisions, and available execution context."
            id="architecture-heading"
            title="AERIQ pipeline architecture"
          />
          <PipelineArchitecture
            latestExecution={execution}
            snapshotPipeline={publishedPipeline}
          />
        </section>
      </div>
    </PageFrame>
  );
}
