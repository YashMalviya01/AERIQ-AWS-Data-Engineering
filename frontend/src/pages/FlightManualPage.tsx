import { useState, type ReactNode } from 'react';
import { BookOpen, ChevronRight } from 'lucide-react';
import { PipelineArchitecture } from '../components/pipeline/PipelineArchitecture';
import { PageFrame } from '../components/layout/PageFrame';
import { Card } from '../components/ui/Card';
import { PAGE_ROUTES } from '../config/routes';

const page = PAGE_ROUTES.find((route) => route.path === '/manual')!;

const CHAPTERS = [
  ['01', 'Mission Briefing'],
  ['02', 'System Architecture'],
  ['03', 'Data Sources'],
  ['04', 'Data Ingestion'],
  ['05', 'Medallion Architecture'],
  ['06', 'Data Modelling'],
  ['07', 'Pipeline Orchestration'],
  ['08', 'Security and Authentication'],
  ['09', 'Testing and Data Quality'],
  ['10', 'CI/CD and Deployment'],
  ['11', 'Cost Engineering'],
  ['12', 'Technology Stack'],
  ['13', 'Project Repository'],
] as const;

const GOLD_DIMENSIONS = [
  ['dim_aircraft', 'Key: aircraft_key. One row per ICAO24 aircraft; latest non-null identity fields and observation coverage.'],
  ['dim_aircraft_type', 'Key: aircraft_type_key. One row per aircraft type; normalized type label and available description.'],
  ['dim_airports', 'Key: airport_key. One selected row per airport_id; airport identity, location, and reference attributes.'],
  ['dim_date', 'Key: date_key. One calendar date; date, calendar, week, and weekend attributes.'],
  ['dim_regions', 'Key: region_key. One configured region_id; display name and its matched airport context where available.'],
  ['dim_routes', 'Key: route_key. One code-system / departure / arrival tuple; sampled observations and optional departure_airport_key / arrival_airport_key.'],
  ['dim_time', 'Key: time_key. One hour-and-minute combination; time_key represents HHMM.'],
] as const;

const GOLD_FACTS = [
  ['fact_aircraft_positions', 'Key: position_key; grain: observation_id + region_id. Carries aircraft_key, aircraft_type_key, region_key, date_key, and time_key with movement/location measures.'],
  ['fact_aircraft_trajectories', 'Key: trajectory_key; grain: trajectory_point_id. Carries aircraft_key, aircraft_type_key, date_key, and time_key with sampled historical movement attributes.'],
  ['fact_altitude_distribution', 'Key: altitude_distribution_key; grain: region + snapshot + altitude band. Carries region_key, date_key, and time_key with observation and unique-aircraft counts.'],
  ['fact_atmospheric_conditions', 'Key: atmosphere_key; grain: qualifying observation_id + region_id. Carries aircraft_key, region_key, date_key, and time_key with validated weather measures.'],
  ['fact_daily_traffic', 'Key: daily_traffic_key; grain: sampled date + region. Carries region_key and date_key with traffic totals and snapshot coverage.'],
  ['fact_network_statistics', 'Key: network_key; grain: source network snapshot. Carries date_key and time_key with aircraft, BEAST, and MLAT counts.'],
  ['fact_regional_traffic', 'Key: traffic_key; grain: region + snapshot. Carries region_key, date_key, and time_key with entity, aircraft, airborne, and ground totals.'],
  ['fact_speed_distribution', 'Key: speed_distribution_key; grain: region + snapshot + speed band. Carries region_key, date_key, and time_key with observation and unique-aircraft counts.'],
] as const;

const CHAPTER_ID = (number: string) => `flight-manual-${number}`;

function Chapter({
  number,
  title,
  children,
}: {
  number: string;
  title: string;
  children: ReactNode;
}) {
  return (
    <section aria-labelledby={`${CHAPTER_ID(number)}-title`} className="manual-chapter" id={CHAPTER_ID(number)}>
      <div className="manual-chapter__number">{number}</div>
      <div className="manual-chapter__body">
        <p className="eyebrow">CHAPTER {number}</p>
        <h2 id={`${CHAPTER_ID(number)}-title`}>{title}</h2>
        {children}
      </div>
    </section>
  );
}

function TableList({ rows }: { rows: readonly (readonly [string, string])[] }) {
  return (
    <div className="manual-table-wrap">
      <table className="manual-table">
        <thead><tr><th scope="col">Gold table</th><th scope="col">Grain and analytical responsibility</th></tr></thead>
        <tbody>
          {rows.map(([name, description]) => (
            <tr key={name}><th scope="row"><code>{name}</code></th><td>{description}</td></tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function FlightManualPage() {
  const [activeChapter, setActiveChapter] = useState('01');

  return (
    <PageFrame page={page}>
      <div className="manual-page">
        <section className="manual-cover card" aria-label="Flight manual introduction">
          <div className="manual-cover__mark"><BookOpen aria-hidden="true" size={22} /></div>
          <div>
            <p className="eyebrow">AERIQ / TECHNICAL FLIGHT MANUAL</p>
            <h2>How the aviation data journey works.</h2>
            <p>A factual guide to the implemented system, operational controls, and current publication boundary.</p>
          </div>
          <span className="manual-cover__edition">ENGINEERING REFERENCE · 13 CHAPTERS</span>
        </section>

        <div className="manual-layout">
          <nav aria-label="Flight manual chapters" className="manual-nav">
            <p className="eyebrow">CONTENTS</p>
            <ol>
              {CHAPTERS.map(([number, title]) => (
                <li key={number}>
                  <a
                    aria-current={activeChapter === number ? 'location' : undefined}
                    className={activeChapter === number ? 'manual-nav__link manual-nav__link--active' : 'manual-nav__link'}
                    href={`#${CHAPTER_ID(number)}`}
                    onClick={() => setActiveChapter(number)}
                  >
                    <span>{number}</span><span>{title}</span><ChevronRight aria-hidden="true" size={14} />
                  </a>
                </li>
              ))}
            </ol>
          </nav>

          <article className="manual-content">
            <Chapter number="01" title="Mission Briefing">
              <p>AERIQ turns sampled aviation observations into a curated, read-only analytics dashboard. The workflow collects data, preserves raw payloads, validates and models them, then prepares one shared snapshot for the dashboard API.</p>
              <div className="manual-callout">
                <strong>Measurement boundary</strong>
                <p>Traffic represents sampled regional observations, not complete global air traffic. Collection uses configured regional locations, an ADSB.lol request radius capped at 250 nautical miles, and bounded trace selection; values are not global totals or a continuous census.</p>
              </div>
              <p>Data updates are manually initiated by an authenticated administrator through the existing Update Data control. Public visitors can read dashboard routes but cannot start ingestion.</p>
            </Chapter>

            <Chapter number="02" title="System Architecture">
              <p>Follow the data plane from provider APIs through SQS, Bronze, Athena Silver and Gold processing, snapshot validation, private object storage, and the dashboard API. The control plane authorizes and coordinates that journey; SNS notifications are triggered from Step Functions events rather than carrying data.</p>
              <PipelineArchitecture compact />
            </Chapter>

            <Chapter number="03" title="Data Sources">
              <div className="manual-source-grid">
                <Card className="manual-source-card">
                  <h3>ADSB.lol</h3>
                  <p>Supplies regional aircraft position observations, selected aircraft traces, and network statistics through the ingestion client.</p>
                  <code>api.adsb.lol</code>
                </Card>
                <Card className="manual-source-card">
                  <h3>AirLabs</h3>
                  <p>AirLabs remains integrated behind separate producer and consumer storage controls. Public redistribution is a separate decision: unconfirmed or prohibited provider inputs are excluded before public dimensions and aggregates are computed.</p>
                  <code>airlabs.co/api/v9/flights</code>
                </Card>
                <Card className="manual-source-card">
                  <h3>OurAirports</h3>
                  <p>Supplies airport reference data as CSV, including airport identifiers and coordinates. A refresh is optional rather than part of every default ingestion run.</p>
                  <code>ourairports.com/data/airports.csv</code>
                </Card>
              </div>
              <div className="manual-callout manual-callout--warning">
                <strong>Redistribution and sampling limitation</strong>
                <p>The owner confirms that redistribution rights have been approved for the intended AirLabs snapshot analytics and dashboard API delivery after reviewing its documentation; no separate written grant is claimed. Public outputs remain filtered by explicit provider and output-scope decisions. ADSB.lol attribution and ODbL conditions apply to its published collection; OurAirports reference data is Public Domain. Storage controls and broader reuse rights remain separate. Observations are sampled, not a global census.</p>
              </div>
            </Chapter>

            <Chapter number="04" title="Data Ingestion">
              <p>A manually started Step Functions execution invokes a Python Lambda producer. The producer meters and paces provider requests, records run expectations, stages raw payloads in S3, then sends compact references to Amazon SQS. A separate Lambda consumer validates and persists those objects to Bronze.</p>
              <ul className="manual-bullets">
                <li>SQS buffers work and routes repeatedly failed messages to a dead-letter queue.</li>
                <li>Claim-check events carry object keys and checksums, not the full provider payload.</li>
                <li>The consumer checks sizes, SHA-256, dataset shape, and record counts before writing.</li>
                <li>Conditional create-only S3 writes and deterministic event identifiers make duplicate deliveries safe to reconcile.</li>
                <li>Partial batch failure responses allow failed messages to be retried without replaying successful items.</li>
                <li>Orchestration compares expected and processed event IDs, records, and payload bytes before continuing.</li>
              </ul>
            </Chapter>

            <Chapter number="05" title="Medallion Architecture">
              <div className="manual-layer-grid">
                <Card className="manual-layer-card"><span>01 / RAW</span><h3>Bronze</h3><p>Source-shaped JSON and CSV objects, partitioned by dataset, ingestion date, and run. The durable landing layer retains provider context for downstream processing.</p></Card>
                <Card className="manual-layer-card"><span>02 / CURATED</span><h3>Silver</h3><p>Athena SQL CTAS normalizes aircraft positions and trajectories, airport references, route enrichment, and network statistics. SQL quality checks gate the ETL.</p></Card>
                <Card className="manual-layer-card"><span>03 / ANALYTICS</span><h3>Gold</h3><p>Athena SQL builds seven dimensions and eight facts, then validates table metrics and quality results before snapshot assembly.</p></Card>
              </div>
              <p>Although Glue and PySpark definitions and code exist in the repository, the current Step Functions processing path invokes the processing Lambda and Athena SQL. Glue/PySpark is not described here as the active engine.</p>
              <details className="manual-disclosure">
                <summary>Representative transformations</summary>
                <ul>
                  <li>Silver position and trace records are standardized and associated with run lineage.</li>
                  <li>Gold traffic facts aggregate by region, sampled snapshot or date, and (where applicable) altitude or speed band.</li>
                  <li>Route dimensions normalize available IATA/ICAO codes and resolve departure and arrival airport attributes when matches exist.</li>
                </ul>
              </details>
            </Chapter>

            <Chapter number="06" title="Data Modelling">
              <p>The Gold SQL defines a dimensional analytical model. The listed keys and joins describe query-level relationships only; the definitions do not declare enforced relational foreign-key constraints.</p>
              <div aria-label="Gold model relationships" className="manual-erd">
                <div className="manual-erd__dimensions">
                  <h3>Dimensions · descriptive context</h3>
                  {GOLD_DIMENSIONS.map(([name, description]) => (
                    <div className="manual-erd__entity" key={name}><code>{name}</code><span>{description}</span></div>
                  ))}
                </div>
                <div aria-hidden="true" className="manual-erd__link-label">Dimension keys used by fact SQL · joins are analytical, not enforced</div>
                <div className="manual-erd__facts">
                  <h3>Facts · measured observations</h3>
                  {GOLD_FACTS.map(([name, description]) => (
                    <div className="manual-erd__entity" key={name}><code>{name}</code><span>{description}</span></div>
                  ))}
                </div>
              </div>
              <details className="manual-disclosure">
                <summary>Inspect all table grains and responsibilities</summary>
                <h3>Seven dimensions</h3>
                <TableList rows={GOLD_DIMENSIONS} />
                <h3>Eight facts</h3>
                <TableList rows={GOLD_FACTS} />
              </details>
              <div className="manual-callout">
                <strong>Verified relationship examples</strong>
                <p>Position and trajectory facts carry aircraft and aircraft-type keys plus date/time keys; regional traffic facts carry region and date/time keys; Gold route rows carry optional departure/arrival airport keys when those airports resolve.</p>
              </div>
            </Chapter>

            <Chapter number="07" title="Pipeline Orchestration">
              <p>Step Functions runs initialization, a DynamoDB execution-lock gate, producer invocation, and event reconciliation. It then invokes Bronze normalization/catalog registration and validation, Silver SQL validation/ETL/validation, Gold ETL/validation, and the dashboard publisher.</p>
              <ol className="manual-steps">
                <li><strong>Initialize & lock</strong><span>Assign execution/run identifiers and acquire conditional execution ownership.</span></li>
                <li><strong>Ingest & reconcile</strong><span>Wait for consumer completion, checking event IDs, records, and bytes before advancing.</span></li>
                <li><strong>Process & validate</strong><span>Gate Bronze, Silver, and Gold processing on their corresponding validations.</span></li>
                <li><strong>Validate snapshot</strong><span>Publisher validates Gold manifests and the snapshot contract for the same execution ID.</span></li>
                <li><strong>Finalize & release</strong><span>Record terminal status and release the lock on successful completion; failures are recorded and retain the lock for safe recovery.</span></li>
              </ol>
              <div className="manual-callout manual-callout--warning">
                <strong>Publication configuration and observed snapshots</strong>
                <p>The repository state-machine definition calls the publisher with <code>validate_only: false</code>, and the repository publisher template sets <code>PUBLICATION_ENABLED</code> to true. These files describe repository intent, not verified deployment state. Publication still requires validated Gold data and explicit provider redistribution decisions. A successful execution alone does not identify the snapshot currently displayed.</p>
              </div>
            </Chapter>

            <Chapter number="08" title="Security and Authentication">
              <ul className="manual-bullets">
                <li>The browser uses Cognito OAuth authorization code flow with PKCE; the SPA client has no client secret.</li>
                <li>Public GET routes expose health, latest execution metadata, and the dashboard snapshot. Pipeline start and per-execution status routes are protected by the API Gateway Cognito JWT authorizer.</li>
                <li>The API Lambda checks for an access token and membership in the configured administrator group before privileged actions.</li>
                <li>Dashboard S3 storage is private; browsers request snapshot data through the API rather than direct bucket access.</li>
                <li>IAM roles are separated by service and resource-scoped where practical: policies name the snapshot object, Gold/manifests prefixes, DynamoDB state and lock tables, Athena workgroup, and Step Functions-invoked Lambda functions.</li>
                <li>Ingestion configuration is loaded from Systems Manager Parameter Store; the optional AirLabs API key is retrieved as a decrypted secure parameter only when the integration is enabled. AirLabs storage remains disabled unless explicitly authorized.</li>
                <li>Cognito administrator accounts require TOTP MFA. No credentials, tokens, or secret values are included in this manual.</li>
              </ul>
            </Chapter>

            <Chapter number="09" title="Testing and Data Quality">
              <p>Repository checks cover Python behavior, browser-facing components, SQL behavior, and end-to-end pipeline contracts.</p>
              <ul className="manual-bullets">
                <li>Python unit and integration tests use pytest.</li>
                <li>Frontend component and route behavior uses Vitest and Testing Library.</li>
                <li>SQL validation exercises Silver transformations and Gold validation checks table and metric expectations.</li>
                <li>Runtime quality gates check Bronze inputs, Silver SQL/outputs, Gold table validation, and publisher snapshot contracts.</li>
                <li>Pipeline integration tests verify manual authorization, execution lifecycle, reconciliation, failure handling, and publication validation.</li>
              </ul>
              <p>Counts vary as tests change, so this guide documents coverage areas rather than a fixed test total.</p>
            </Chapter>

            <Chapter number="10" title="CI/CD and Deployment">
              <p>Infrastructure is defined with AWS SAM and CloudFormation templates, with environment-specific SAM configuration for the service stacks. The repository includes commands and configuration for packaging and deploying those stacks; this documentation does not assert that a pending deployment is currently live.</p>
              <div className="manual-callout manual-callout--warning">
                <strong>Planned integrations</strong>
                <p>Vercel hosting and the final GitHub Actions deployment workflow are planned, not implemented. The repository’s GitHub workflows directory currently contains no deployment workflow.</p>
              </div>
            </Chapter>

            <Chapter number="11" title="Cost Engineering">
              <p>The architecture avoids always-on compute and repeated provider calls for dashboard visitors.</p>
              <ul className="manual-bullets">
                <li>Lambda functions, API Gateway, SQS, and Step Functions provide event-driven serverless execution.</li>
                <li>SQS buffers raw references between collection and persistence; claim-check payloads stay in S3.</li>
                <li>Athena SQL performs analytical transformations and snapshot queries over S3 data.</li>
                <li>Ingestion runs are manual and provider requests are quota-metered instead of continuously scheduled.</li>
                <li>A shared dashboard snapshot is intended to be read by many viewers; TanStack Query caches API data in the browser, and viewers do not call provider APIs.</li>
              </ul>
              <p>No AWS bill, price estimate, or savings claim is asserted here.</p>
            </Chapter>

            <Chapter number="12" title="Technology Stack">
              <div className="manual-stack-grid">
                <StackGroup title="Frontend">React · TypeScript · Vite · React Router · TanStack Query · Motion · Recharts · Three.js · react-globe.gl · Lucide</StackGroup>
                <StackGroup title="Backend">Python 3.12 · AWS Lambda · API Gateway HTTP API · boto3</StackGroup>
                <StackGroup title="Ingestion">ADSB.lol · AirLabs (storage disabled by default) · OurAirports · requests · Amazon SQS</StackGroup>
                <StackGroup title="Storage">Amazon S3 · Amazon DynamoDB</StackGroup>
                <StackGroup title="Processing">Amazon Athena Engine 3 SQL · AWS Glue Data Catalog</StackGroup>
                <StackGroup title="Orchestration">AWS Step Functions · EventBridge · Amazon SNS</StackGroup>
                <StackGroup title="Authentication">Amazon Cognito · OAuth code + PKCE · JWT · TOTP MFA</StackGroup>
                <StackGroup title="Infrastructure">AWS SAM · CloudFormation · IAM</StackGroup>
                <StackGroup title="Testing">pytest · Vitest · Testing Library · Athena SQL validation</StackGroup>
                <StackGroup title="Deployment">SAM stack definitions/configuration present · Vercel and GitHub Actions pending</StackGroup>
              </div>
              <p>Glue/PySpark files are present in the repository, but Athena SQL is the active processing path represented in this manual.</p>
            </Chapter>

            <Chapter number="13" title="Project Repository">
              <p>Key directories separate browser experiences, service handlers, infrastructure, SQL definitions, and verification code.</p>
              <div className="manual-repository">
                <RepoEntry path="frontend/src/" description="Dashboard routes, API/query layer, shared components, design tokens, and tests." />
                <RepoEntry path="src/ingestion/ · src/streaming/" description="Provider collection, S3 claim-check publishing, SQS consumer, and raw Bronze persistence." />
                <RepoEntry path="src/processing/" description="Athena SQL execution, Bronze/Silver/Gold runtime gates, manifests, and legacy Spark transforms." />
                <RepoEntry path="src/orchestration/ · src/api/ · src/publishing/" description="Execution locks/reconciliation, HTTP API, authorization checks, and snapshot build/validation." />
                <RepoEntry path="infrastructure/" description="AWS SAM and CloudFormation definitions for API, auth, processing, orchestration, publisher, and notifications." />
                <RepoEntry path="sql/athena/" description="Bronze catalog/validation SQL plus Silver and Gold transformation definitions." />
                <RepoEntry path="tests/ · frontend/src/test/ · scripts/" description="Python tests, frontend tests, Athena checks, deployment and operational helper scripts." />
              </div>
              <p>No verified public repository URL is available in the repository documentation, so this manual does not publish an unverified link.</p>
            </Chapter>
          </article>
        </div>
      </div>
    </PageFrame>
  );
}

function StackGroup({ title, children }: { title: string; children: ReactNode }) {
  return <Card className="manual-stack-card"><h3>{title}</h3><p>{children}</p></Card>;
}

function RepoEntry({ path, description }: { path: string; description: string }) {
  return <div className="manual-repository__entry"><code>{path}</code><span>{description}</span></div>;
}
