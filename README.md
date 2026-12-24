<div align="center">

# AERIQ
### Aviation Intelligence Platform

**End-to-End Serverless Data Engineering on AWS**

From live aviation data ingestion to actionable analytical intelligence.

[![Live Dashboard](https://img.shields.io/badge/Live_Dashboard-Explore_AERIQ-FF6329?style=for-the-badge)](https://frontend-tv5r.vercel.app)

![AWS](https://img.shields.io/badge/AWS-232F3E?style=flat-square&logo=amazonwebservices&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![SQL](https://img.shields.io/badge/SQL-Analytics-4479A1?style=flat-square)
![React](https://img.shields.io/badge/React-19-61DAFB?style=flat-square&logo=react&logoColor=black)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?style=flat-square&logo=typescript&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel)
![GitHub Actions](https://img.shields.io/badge/GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

[![Backend CI](https://github.com/YashMalviya01/AERIQ-AWS-Data-Engineering/actions/workflows/backend-ci.yml/badge.svg)](https://github.com/YashMalviya01/AERIQ-AWS-Data-Engineering/actions/workflows/backend-ci.yml)
[![Frontend CI](https://github.com/YashMalviya01/AERIQ-AWS-Data-Engineering/actions/workflows/frontend-ci.yml/badge.svg)](https://github.com/YashMalviya01/AERIQ-AWS-Data-Engineering/actions/workflows/frontend-ci.yml)

</div>

---

<img width="1280" height="800" alt="Screenshot 2026-12-24 at 2 26 42 PM" src="https://github.com/user-attachments/assets/2d87cad6-2509-40ce-8c0d-62b8b55f7069" />
<img width="1280" height="800" alt="Screenshot 2026-12-24 at 2 26 55 PM" src="https://github.com/user-attachments/assets/02ac9fe7-c694-4066-b814-a458a8460f86" />
<img width="1280" height="800" alt="Screenshot 2026-12-24 at 2 27 09 PM" src="https://github.com/user-attachments/assets/0fd45917-39db-46df-838b-87228ac73fa0" />
<img width="1280" height="800" alt="Screenshot 2026-12-24 at 2 27 22 PM" src="https://github.com/user-attachments/assets/497c5147-6c96-4674-98a3-f40c072997b6" />


## 01. Project Overview

AERIQ is an end-to-end aviation intelligence platform designed to
collect, process, validate, model and visualize real-world aviation
data using a serverless AWS data engineering architecture.

The platform transforms heterogeneous aviation observations into
structured analytical datasets through a Bronze, Silver and Gold
medallion architecture.

A production-deployed interactive dashboard provides aircraft
intelligence, regional traffic analytics, geographical visualization,
flight operations analysis and pipeline observability.

The project emphasizes:

- Production-oriented data engineering practices.
- Event-driven ingestion and asynchronous processing.
- Scalable serverless infrastructure.
- Dimensional data modelling.
- Automated data quality validation.
- Secure API development.
- Infrastructure as Code.
- Automated software quality checks.
- Cost-conscious cloud architecture.
- Responsible data publication.

### Live Application

**[Explore the AERIQ Aviation Intelligence Platform](https://frontend-tv5r.vercel.app)**

The dashboard is publicly accessible in read-only mode.

Data refresh and pipeline execution are restricted to authenticated
administrators.

---

## 02. Engineering Highlights

| Engineering Metric | Validated Result |
|---|---:|
| Aviation data sources | 3 |
| Monitored aviation regions | 20 |
| Medallion architecture layers | 3 |
| Silver analytical tables | 5 |
| Gold dimension tables | 7 |
| Gold fact tables | 8 |
| Gold analytical tables/views | 15 |
| Step Functions states | 31 |
| Infrastructure templates | 9 |
| Backend unit tests | 607 |
| Frontend tests | 126 |
| Total automated tests | 733 |
| Dashboard modules | 8 |
| Dashboard documentation chapters | 13 |
| Maximum published snapshot size | 4 MiB |

These figures represent validated development milestones and
architectural limits, not continuously updated operational statistics.

---

## 03. System Architecture

```mermaid
flowchart TD

    A["ADS-B.lol"]
    B["OurAirports"]
    C["AirLabs"]

    A --> P
    B --> P
    C --> P

    P["AWS Lambda Producer"]
    Q["DynamoDB Quota Management"]

    P <--> Q

    P --> S["Amazon S3 Staging"]
    P --> M["Amazon SQS"]
    M --> D["Dead Letter Queue"]

    M --> L["AWS Lambda Consumer"]
    S --> L

    L --> BR["S3 Bronze Layer"]

    BR --> ETL1["Athena SQL Transformation"]
    ETL1 --> SI["S3 Silver Layer"]

    SI --> ETL2["Athena Dimensional Modelling"]
    ETL2 --> GO["S3 Gold Layer"]

    GC["AWS Glue Data Catalog"] --- ETL1
    GC --- ETL2

    GO --> V["Data Quality Validation"]
    V --> PUB["Lambda Snapshot Publisher"]

    PUB --> SNAP["Private S3 Dashboard Snapshots"]

    SNAP --> API["API Gateway and Lambda API"]

    API --> UI["React Dashboard on Vercel"]

    AUTH["Amazon Cognito"] --> API

    UI -->|"Authorized manual refresh"| API
    API -->|"Start execution"| SF["AWS Step Functions"]

    SF -.-> P
    SF -.-> ETL1
    SF -.-> ETL2
    SF -.-> V
    SF -.-> PUB

    SF --> CW["Amazon CloudWatch"]
    SF --> EB["Amazon EventBridge"]
    EB --> SNS["Amazon SNS"]

    GH["GitHub Actions"] -.-> TEST["Automated Quality Checks"]
    REPO["GitHub Repository"] --> GH
    REPO -->|"Frontend deployment"| UI
```

### Architectural Principles

- Decouple data producers from consumers.
- Store large payloads in object storage rather than message queues.
- Use immutable ingestion records and idempotent processing.
- Separate raw, standardized and analytical datasets.
- Validate analytical outputs before publication.
- Serve precomputed snapshots rather than executing analytical
  queries for every dashboard request.
- Separate public data access from administrative operations.
- Prevent unnecessary provider requests and concurrent pipeline runs.

---

## 04. Technology Stack

| Category | Technologies |
|---|---|
| Programming | Python 3.12, SQL, TypeScript, JavaScript |
| Data ingestion | AWS Lambda, Amazon SQS |
| Object storage | Amazon S3 |
| Data processing | Amazon Athena, SQL |
| Additional processing implementation | AWS Glue, PySpark |
| Data catalogue | AWS Glue Data Catalog |
| Storage formats | JSON, Apache Parquet, Snappy |
| Operational state | Amazon DynamoDB |
| Orchestration | AWS Step Functions |
| API layer | Amazon API Gateway, AWS Lambda |
| Authentication | Amazon Cognito |
| Authorization | IAM, Cognito administrator groups |
| Monitoring | Amazon CloudWatch |
| Event routing | Amazon EventBridge |
| Notifications | Amazon SNS |
| Infrastructure as Code | AWS SAM, CloudFormation |
| Frontend | React, TypeScript, Vite, Tailwind CSS |
| Data visualization | Recharts, Three.js, react-globe.gl |
| Animation | Motion |
| Client state | TanStack Query |
| Routing | React Router |
| Backend testing | Pytest |
| Frontend testing | Vitest |
| Code quality | Ruff, ESLint, TypeScript |
| Infrastructure validation | cfn-lint |
| Dependency management | uv, npm |
| Version control | Git, GitHub |
| Continuous integration | GitHub Actions |
| Frontend deployment | Vercel |
| Development environment | VS Code, macOS |

The deployed analytical pipeline uses Athena SQL as its processing
engine. Glue and PySpark implementations are retained as part of the
project's engineering development.

---

## 05. Data Sources

| Provider | Purpose |
|---|---|
| ADS-B.lol | Aircraft positions, aviation observations and available trajectory data |
| OurAirports | Airport reference data, geographical coordinates and airport metadata |
| AirLabs | Permitted route intelligence and limited aircraft enrichment |

### Data Usage Policy

AERIQ uses real aviation observations rather than generated
operational datasets.

Provider-specific publication controls determine which fields
and derived datasets are eligible for public exposure.

AirLabs integration is restricted to the configured route and
enrichment scope. Broader storage or redistribution rights are
not assumed.

Raw provider payloads and private analytical datasets are not
distributed through this repository.

The platform represents sampled aviation activity across monitored
regions and is not a comprehensive global air traffic surveillance
system.

---

## 06. Data Ingestion

The ingestion architecture uses an event-driven producer-consumer
pattern.

```mermaid
flowchart LR
    A["Aviation Providers"] --> B["Lambda Producer"]
    B --> C["S3 Staging Payload"]
    B --> D["SQS Object Reference"]
    D --> E["Lambda Consumer"]
    C --> E
    E --> F["Validated Bronze Record"]
    D --> G["Dead Letter Queue"]
```

### Producer Responsibilities

- Retrieve aviation data from configured providers.
- Apply provider-specific request controls.
- Validate and serialize incoming payloads.
- Calculate payload checksums.
- Write payloads to Amazon S3 staging.
- Publish lightweight object references to Amazon SQS.

### Consumer Responsibilities

- Retrieve referenced payloads from Amazon S3.
- Verify payload integrity.
- Validate message and payload structures.
- Prevent duplicate ingestion.
- Write validated Bronze records.
- Record processing outcomes.
- Support partial batch failure handling.

### Claim-Check Pattern

Large aviation payloads are stored in Amazon S3.

Amazon SQS carries lightweight references to those payloads,
reducing message size and decoupling ingestion from downstream
processing.

This pattern improves reliability and supports asynchronous
processing without transmitting complete datasets through the queue.

---

## 07. API Quota Management

Provider requests are protected using DynamoDB-backed quota
management.

Quota reservations occur before external API requests, preventing
concurrent workers from independently exceeding configured limits.

```mermaid
flowchart TD
    A["Provider Request"] --> B["DynamoDB Atomic Quota Reservation"]
    B --> C{"Quota Available?"}
    C -->|Yes| D["Reserve Request"]
    D --> E["Call Provider API"]
    C -->|No| F["Block External Request"]
```

The quota system contributes to provider compliance, predictable
resource consumption and cost control.

---

## 08. Medallion Architecture

AERIQ separates data into three logical storage layers.

```mermaid
flowchart LR
    A["Bronze<br/>Validated Source Records"] -->
    B["Silver<br/>Standardized Datasets"] -->
    C["Gold<br/>Analytical Data Model"] -->
    D["Published Dashboard Snapshot"]

    style A fill:#985D32,color:#FFFFFF
    style B fill:#C4C9CD,color:#242829
    style C fill:#C9A227,color:#242829
    style D fill:#4B9876,color:#FFFFFF
```

### Bronze Layer

The Bronze layer preserves validated source observations and
associated ingestion metadata.

Responsibilities include:

- Source-level traceability.
- Payload integrity.
- Duplicate prevention.
- Ingestion timestamps.
- Execution identifiers.
- Source provenance.

### Silver Layer

The Silver layer transforms source-specific structures into
standardized analytical datasets.

Responsibilities include:

- Schema normalization.
- Data type conversion.
- Timestamp standardization.
- Null and invalid value handling.
- Aircraft identifier normalization.
- Airport and route standardization.
- Columnar Parquet storage.

Five Silver analytical tables provide the standardized foundation
for downstream modelling.

### Gold Layer

The Gold layer contains business-oriented analytical datasets
organized into seven dimensions and eight facts.

Responsibilities include:

- Dimensional modelling.
- Aircraft intelligence.
- Regional traffic aggregation.
- Flight operations analysis.
- Route network intelligence.
- Temporal traffic analysis.
- Dashboard-ready analytical outputs.

---

## 09. Dimensional Data Model

AERIQ implements a dimensional analytical model with seven
dimension tables and eight fact tables.

### Dimension Tables

| Dimension | Purpose |
|---|---|
| dim_aircraft | Aircraft identifiers and available aircraft attributes |
| dim_airports | Airport reference information and geographical metadata |
| dim_regions | Monitored aviation regions |
| dim_routes | Resolved and unresolved route connections |
| dim_aircraft_type | Aircraft type classifications |
| dim_date | Calendar-based analytical attributes |
| dim_time | Time-based analytical attributes |

### Fact Table Domains

| Fact Domain | Analytical Purpose |
|---|---|
| Aircraft positions | Observed aircraft activity and geographical positions |
| Aircraft trajectories | Available historical position observations |
| Regional traffic | Aviation activity across monitored regions |
| Altitude distribution | Aircraft altitude classifications |
| Speed distribution | Aircraft speed classifications |
| Network statistics | Sampled route connectivity and network activity |
| Atmospheric conditions | Available atmospheric observation metrics |
| Daily traffic | Date-based aviation activity |

### Conceptual Analytical Model

```mermaid
flowchart TB
    A["Aircraft Dimension"]
    B["Airport Dimension"]
    C["Region Dimension"]
    D["Route Dimension"]
    E["Aircraft Type Dimension"]
    F["Date Dimension"]
    G["Time Dimension"]

    H["Gold Analytical Fact Tables"]

    A --> H
    B --> H
    C --> H
    D --> H
    E --> H
    F --> H
    G --> H

    H --> I["Aircraft Intelligence"]
    H --> J["Traffic Analytics"]
    H --> K["Regional Intelligence"]
    H --> L["Flight Operations"]
    H --> M["Route Network Analysis"]
```

This diagram represents conceptual analytical relationships.
It does not imply that every fact table contains foreign keys
to every dimension.

---

## 10. Pipeline Orchestration

AWS Step Functions coordinates the complete data lifecycle.

The validated state machine contains 31 states, including
processing tasks, decisions, reconciliation, failure handling
and terminal states.

```mermaid
flowchart TD
    A["Initialize Execution"] --> B["Acquire Execution Lock"]
    B --> C{"Lock Acquired?"}
    C -->|No| BUSY["Pipeline Busy"]
    C -->|Yes| D["Record Execution Start"]

    D --> E["Run Ingestion"]
    E --> F["Reconcile Consumer Processing"]

    F --> G{"Reconciliation Complete?"}
    G -->|Wait and Retry| F
    G -->|Success| H["Normalize and Register Bronze"]
    G -->|Failure or Timeout| ERR["Record Failure"]

    H --> I["Validate Bronze"]
    I --> J["Validate Silver SQL"]
    J --> K["Execute Silver ETL"]
    K --> L["Validate Silver"]
    L --> M["Execute Gold ETL"]
    M --> N["Validate Gold"]
    N --> O["Publish Dashboard Snapshot"]
    O --> P["Verify Publication"]
    P --> Q["Record Success"]
    Q --> R["Release Execution Lock"]
    R --> S{"Lock Released?"}
    S -->|Yes| T["Pipeline Succeeded"]
    S -->|No| U["Lock Release Failed"]

    H -.-> ERR
    K -.-> ERR
    M -.-> ERR
    N -.-> ERR
    O -.-> ERR

    ERR --> FAIL["Pipeline Failed"]
```

### Execution Safeguards

- Atomic execution lock acquisition.
- Prevention of overlapping pipeline executions.
- Bounded reconciliation polling.
- Stage-specific failure handling.
- Execution-scoped processing identifiers.
- Validation before dashboard publication.
- Ownership-aware lock release.
- Explicit terminal execution states.

Failed executions retain operational state for controlled
recovery where necessary.

The diagram summarizes the orchestration flow; the complete
Amazon States Language definition is maintained in the repository.

---

## 11. Data Quality and Validation

Data quality is enforced throughout the pipeline rather than
being limited to the final dashboard.

### Validation Categories

- Source payload integrity.
- Schema conformity.
- Required field validation.
- Data type consistency.
- Duplicate detection.
- Processing reconciliation.
- Referential integrity checks.
- Geographical coordinate validation.
- Route resolution.
- Analytical table validation.
- Snapshot contract validation.
- Provider publication eligibility.

The publisher verifies successful Gold processing and validation
manifests before generating a dashboard snapshot.

A previously verified execution validated 15 Gold analytical
tables/views with 97 successful checks and zero failed checks.

These are historical execution results rather than guarantees
for every future pipeline run.

---

## 12. Dashboard Publication Architecture

A dedicated Lambda publisher converts validated Gold analytical
datasets into a bounded JSON snapshot.

```mermaid
flowchart TD
    A["Validated Gold Data"] --> B["Publication Eligibility Checks"]
    B --> C["Snapshot Construction"]
    C --> D["Schema and Size Validation"]
    D --> E["Execution-Specific Archive"]
    E --> F["Conditional Latest Snapshot Update"]
    F --> G["API Serving Layer"]
    G --> H["AERIQ Dashboard"]
```

### Publication Safeguards

- Maximum snapshot size of 4 MiB.
- Shared backend and frontend schema contract.
- Provider-specific field eligibility.
- Archive-first publication.
- Conditional latest-snapshot updates.
- Protection against stale execution overwrites.
- Private S3 object storage.
- Explicit representation of unavailable metrics.

The dashboard retrieves precomputed analytical snapshots instead
of running Athena queries for each visitor.

This separates analytical processing costs from public dashboard
traffic.

---

## 13. REST API

The API layer is implemented using Amazon API Gateway and
Python-based AWS Lambda functions.

### Public Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/v1/health | API health |
| GET | /api/v1/dashboard | Latest published dashboard snapshot |
| GET | /api/v1/pipeline/latest | Latest pipeline status |

### Protected Endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| POST | /api/v1/pipeline/run | Start an authorized pipeline execution |
| GET | /api/v1/pipeline/status/{id} | Retrieve execution-specific status |

Protected operations require valid authentication and
administrator authorization.

The API implements structured responses, error handling,
request validation and controlled cross-origin access.

---

## 14. Security Architecture

AERIQ separates public analytical access from privileged
administrative operations.

```mermaid
flowchart TD
    A["Dashboard Visitor"] --> B{"Requested Operation"}
    B -->|"Read Published Analytics"| C["Public Read-Only API"]
    B -->|"Execute Pipeline"| D["Cognito Authentication"]
    D --> E["JWT Validation"]
    E --> F["Administrator Group Authorization"]
    F -->|Authorized| G["Start Step Functions Execution"]
    F -->|Unauthorized| H["HTTP 401 or 403"]
```

### Security Controls

- Amazon Cognito authentication.
- OAuth authorization code flow with PKCE.
- Administrator group authorization.
- TOTP-based multi-factor authentication.
- Backend enforcement of privileged operations.
- Least-privilege-oriented IAM policies.
- Private S3 data and snapshot storage.
- Server-side provider credentials.
- Controlled CORS configuration.
- Restricted pipeline execution.
- Environment-based configuration.
- Repository exclusion of credentials and raw datasets.

Public visitors cannot initiate data ingestion simply by
accessing the dashboard.

Frontend visibility controls are supplemented by backend
authorization rather than being treated as a security boundary.

---

## 15. Interactive Aviation Dashboard

The AERIQ dashboard provides eight integrated analytical modules.

| Module | Capabilities |
|---|---|
| Overview | Aviation KPIs, traffic composition and network summaries |
| Global Radar | Interactive 3D globe, aircraft positions, trajectories and route connections |
| Aircraft Explorer | Searchable aircraft intelligence and aircraft type analysis |
| Traffic Analytics | Temporal traffic patterns and regional comparisons |
| Regional Intelligence | Aviation activity across 20 monitored regions |
| Flight Operations | Altitude, speed, vertical movement and available atmospheric metrics |
| Pipeline Monitor | Execution status, validation results and publication information |
| Project Manual | Integrated architecture and engineering documentation |

### Frontend Engineering

- Responsive React and TypeScript application.
- Lazy-loaded analytical modules.
- Interactive WebGL geographical visualization.
- Shared snapshot caching.
- Controlled request retry behavior.
- Accessible interactive controls.
- Reduced-motion support.
- Explicit loading, unavailable and stale-data states.
- Administrator-only refresh controls.

### Design System

| Colour | Hex |
|---|---|
| Titanium Mist | #E8EDF2 |
| Runway Charcoal | #242829 |
| Titanium Silver | #C4C9CD |
| Aviation Orange | #FF6329 |
| Champagne Gold | #B9A17B |
| Radar Green | #4B9876 |
| Emirates Red | #D71921 |
| Lufthansa Yellow | #FFAD00 |
| Lufthansa Navy | #05164D |

The visual identity is inspired by aviation instrumentation,
airport infrastructure and premium aeronautical design.

**[Launch the Live Dashboard](https://frontend-tv5r.vercel.app)**

---

## 16. Monitoring and Observability

AERIQ uses AWS-native monitoring and operational notification
services.

| Service | Responsibility |
|---|---|
| CloudWatch Logs | Lambda and API execution logging |
| CloudWatch Alarms | Passive monitoring; alarm actions are disabled |
| Step Functions | Execution history and stage-level visibility |
| DynamoDB | Pipeline execution state and locking |
| EventBridge | Terminal execution event routing |
| SNS | Pipeline terminal-event email notifications |
| SQS Dead Letter Queue | Failed message isolation |

Operational records and processing manifests provide visibility
into ingestion, transformation, validation and publication.

---

## 17. Continuous Integration and Deployment

```mermaid
flowchart LR
    A["Local Development"] --> B["Git Commit"]
    B --> C["GitHub Repository"]

    C --> D["Backend CI"]
    C --> E["Frontend CI"]

    D --> F["Python Lint and Unit Tests"]
    D --> G["Lambda Packaging"]
    D --> H["Infrastructure Validation"]

    E --> I["ESLint and Type Checking"]
    E --> J["Frontend Tests"]
    E --> K["Production Build"]

    C --> L["Vercel Git Integration"]
    L --> M["Production Dashboard"]
```

### Backend CI

- Python 3.12 environment provisioning.
- Java 17 provisioning for PySpark tests.
- Locked Python dependency installation.
- Ruff linting.
- Isolated backend unit tests.
- Lambda package validation.
- Offline infrastructure validation.
- Step Functions graph validation.

### Frontend CI

- Node.js environment provisioning.
- Locked npm dependency installation.
- Python environment for cross-language contract tests.
- ESLint validation.
- TypeScript type checking.
- Frontend unit and contract tests.
- Production application build.

### Deployment Strategy

The frontend is deployed through Vercel's Git integration.

AWS infrastructure is managed through controlled SAM and
CloudFormation deployments.

GitHub Actions performs software quality checks without
automatically starting the aviation ingestion pipeline.

No production AWS credentials are required by the CI workflows.

---

## 18. Testing Strategy

| Test Category | Validated Count |
|---|---:|
| Backend unit tests | 607 |
| Frontend tests | 126 |
| Total automated tests | 733 |

### Backend Test Coverage Areas

- Provider integrations.
- Quota reservation.
- Ingestion validation.
- Message processing.
- Deduplication.
- Execution locking.
- Reconciliation.
- SQL processing.
- Data quality validation.
- Authentication and authorization.
- REST API behavior.
- Dashboard publication.
- Snapshot safeguards.
- Lambda packaging.

### Frontend Test Coverage Areas

- Dashboard components.
- Snapshot contract compatibility.
- API client behavior.
- Authentication flows.
- Cache behavior.
- Data formatting.
- Visualization components.
- Loading and error states.
- Publication eligibility handling.

### Infrastructure Validation

| Validation | Result |
|---|---:|
| CloudFormation/SAM templates | 9 |
| Step Functions states | 31 |
| Infrastructure validation errors | 0 |
| Infrastructure validation warnings | 0 |

The local test runners include network guards and test
configuration to reduce unintended external service access.

These guards are not a substitute for an operating-system-level
network sandbox.

---

## 19. Cost Engineering

AERIQ was designed with cost-conscious cloud engineering
principles.

| Strategy | Benefit |
|---|---|
| Serverless Lambda execution | Avoid continuously running application servers |
| On-demand pipeline execution | Prevent unnecessary scheduled ingestion |
| DynamoDB quota management | Limit external provider consumption |
| S3 object storage | Separate storage from compute |
| Parquet and Snappy | Reduce analytical data scanning |
| Athena SQL processing | Avoid persistent analytical clusters |
| Athena workgroup scan controls | Bound individual query consumption |
| Precomputed snapshots | Avoid analytical queries for dashboard visitors |
| Bounded snapshot size | Control response payload size |
| Client-side caching | Reduce repeated API requests |
| Execution locking | Prevent duplicate concurrent processing |
| Vercel frontend hosting | Separate frontend hosting from AWS processing |

The architecture is designed to minimize expenditure, not
guarantee zero cloud costs.

Actual charges depend on execution frequency, data volumes,
storage, requests, monitoring and applicable service pricing.

---

## 20. Repository Organization

```text
AERIQ-AWS-Data-Engineering/
├── .github/
│   └── workflows/
│       ├── .gitkeep
│       ├── backend-ci.yml
│       └── frontend-ci.yml
├── config/
│   └── .gitkeep
├── dashboard/
│   └── .gitkeep
├── docs/
│   ├── architecture/
│   │   └── .gitkeep
│   └── implementation/
│       ├── batch-5a.md
│       ├── batch-5c-aws-verification.md
│       ├── batch-5c-evidence
│       ├── batch-5c-provider-permissions.md
│       ├── batch-5c-provider-policy.example.json
│       ├── batch-5c-release-plan.md
│       ├── batch-5c-security-cost.md
│       ├── batch-5c.md
│       ├── batch-6a-airlabs-permission.md
│       ├── batch-6a-deployment-plan.md
│       ├── batch-6a-live-verification.md
│       ├── batch-6b-next-phase.md
│       ├── batch-6b-provider-policy.json
│       ├── batch-6b.md
│       ├── batch-6c-command-record.md
│       ├── batch-6c-provider-policy.json
│       ├── batch-6c-recovery.md
│       ├── batch-6c-verified-results.json
│       ├── batch-6c.md
│       ├── batch-6d-incident-results.json
│       ├── batch-6d-incident.md
│       ├── batch-6d-verified-results.json
│       └── batch-6d.md
├── frontend/
│   ├── public/
│   │   └── earth
│   ├── src/
│   │   ├── api
│   │   ├── app
│   │   ├── auth
│   │   ├── charts
│   │   ├── components
│   │   ├── config
│   │   ├── hooks
│   │   ├── lib
│   │   ├── main.tsx
│   │   ├── pages
│   │   ├── styles
│   │   ├── test
│   │   └── types
│   ├── .env.example
│   ├── .nvmrc
│   ├── eslint.config.js
│   ├── index.html
│   ├── package-lock.json
│   ├── package.json
│   ├── tsconfig.build.json
│   ├── tsconfig.json
│   ├── vercel.json
│   └── vite.config.ts
├── infrastructure/
│   ├── api/
│   │   ├── .gitkeep
│   │   └── template.yaml
│   ├── athena/
│   │   └── template.yaml
│   ├── authentication/
│   │   └── template.yaml
│   ├── frontend/
│   │   └── .gitkeep
│   ├── glue/
│   │   ├── scripts
│   │   └── template.yaml
│   ├── iam/
│   │   ├── .gitkeep
│   │   ├── api_deployment_policy.json
│   │   ├── api_policy.json
│   │   ├── orchestration_policy.json
│   │   ├── processing_policy.json
│   │   ├── publisher_deployment_policy.json
│   │   ├── publisher_policy.json
│   │   ├── publisher_trust_policy.json
│   │   └── stepfunctions_policy.json
│   ├── ingestion/
│   │   └── .gitkeep
│   ├── notifications/
│   │   └── template.yaml
│   ├── orchestration/
│   │   ├── .gitkeep
│   │   ├── state_machine.asl.json
│   │   └── template.yaml
│   ├── processing/
│   │   ├── .gitkeep
│   │   └── template.yaml
│   ├── publishing/
│   │   └── template.yaml
│   ├── s3/
│   │   ├── artifacts-lifecycle.json
│   │   ├── dashboard-lifecycle.json
│   │   └── data-lake-lifecycle.json
│   ├── warehouse/
│   │   └── .gitkeep
│   └── .gitkeep
├── orchestration/
│   └── .gitkeep
├── scripts/
│   ├── api_validation/
│   │   ├── check_airlabs_api.py
│   │   ├── check_airport_api.py
│   │   ├── check_api.py
│   │   ├── check_network_api.py
│   │   ├── check_ourairports.py
│   │   ├── check_routes_api.py
│   │   ├── check_trace_api.py
│   │   └── inspect_routes_api.py
│   ├── athena/
│   │   ├── generate_gold_sql.py
│   │   ├── generate_silver_sql.py
│   │   ├── refactor_aws_profiles.py
│   │   ├── refactor_runtime_paths.py
│   │   └── test_silver_sql.py
│   ├── local/
│   │   ├── bundle_report.mjs
│   │   ├── configure_production_origin.py
│   │   ├── package_lambdas.py
│   │   ├── run_pytest.py
│   │   ├── security_scan.py
│   │   └── validate_infrastructure.py
│   └── orchestration/
│       └── generate_state_machine.py
├── sql/
│   └── athena/
│       ├── bronze
│       ├── gold
│       ├── quarantine
│       ├── silver
│       └── validation
├── src/
│   ├── aeriq_aws_data_engineering/
│   │   └── __init__.py
│   ├── api/
│   │   ├── .gitkeep
│   │   ├── __init__.py
│   │   ├── auth.py
│   │   ├── config.py
│   │   ├── dashboard.py
│   │   ├── handler.py
│   │   ├── pipeline.py
│   │   └── responses.py
│   ├── ingestion/
│   │   ├── __init__.py
│   │   ├── bootstrap_bronze.py
│   │   ├── producer
│   │   ├── recover_bronze.py
│   │   └── requirements.txt
│   ├── orchestration/
│   │   ├── __init__.py
│   │   ├── execution_lock.py
│   │   ├── handler.py
│   │   └── reconciliation.py
│   ├── processing/
│   │   ├── __init__.py
│   │   ├── athena
│   │   ├── common
│   │   ├── gold
│   │   ├── runtime
│   │   └── silver
│   ├── publishing/
│   │   ├── .gitkeep
│   │   ├── __init__.py
│   │   ├── config.py
│   │   ├── handler.py
│   │   ├── policy.py
│   │   ├── provenance.py
│   │   ├── publisher.py
│   │   ├── queries.py
│   │   ├── snapshot_contract.json
│   │   └── validation.py
│   ├── streaming/
│   │   ├── .gitkeep
│   │   ├── __init__.py
│   │   ├── consumer
│   │   └── requirements.txt
│   ├── utils/
│   │   └── .gitkeep
│   └── __init__.py
├── tests/
│   ├── browser/
│   │   ├── verify_final_charts.cjs
│   │   ├── verify_kpis_trails.cjs
│   │   ├── verify_live_snapshot.cjs
│   │   ├── verify_local_roles.cjs
│   │   ├── verify_operational_presentation.cjs
│   │   ├── verify_production_routes.cjs
│   │   ├── verify_reliability.cjs
│   │   └── verify_visuals.cjs
│   ├── fixtures/
│   │   ├── dashboard_snapshot.json
│   │   └── visual_snapshot.cjs
│   ├── integration/
│   │   └── .gitkeep
│   └── unit/
│       ├── .gitkeep
│       ├── test_api_auth.py
│       ├── test_api_dashboard.py
│       ├── test_api_handler.py
│       ├── test_api_pipeline.py
│       ├── test_athena_query_executor.py
│       ├── test_bronze_inventory.py
│       ├── test_consumer.py
│       ├── test_dashboard_publisher.py
│       ├── test_event_publisher.py
│       ├── test_execution_lock.py
│       ├── test_flight_routes.py
│       ├── test_manifest_manager.py
│       ├── test_orchestration_handler.py
│       ├── test_processing_deadline.py
│       ├── test_processing_handler.py
│       ├── test_processing_runtime_config.py
│       ├── test_processing_transforms.py
│       ├── test_producer.py
│       ├── test_publication_safeguards.py
│       ├── test_publication_workflow.py
│       ├── test_quota_manager.py
│       ├── test_reconciliation.py
│       ├── test_release_packaging.py
│       ├── test_settings.py
│       ├── test_silver_runtime_gate.py
│       └── test_trajectories.py
├── .env.example
├── .gitignore
├── .python-version
├── README.md
├── pyproject.toml
├── samconfig.toml
├── template.yaml
└── uv.lock
```

The tree highlights major project components rather than
listing every source file.

---

## 21. Local Development

### Prerequisites

- Git.
- Python 3.12.
- uv package manager.
- Node.js 22.20.0.
- npm.
- Java 17.
- AWS CLI.
- AWS SAM CLI.
- VS Code or an equivalent editor.

### Clone the Repository

```bash
git clone https://github.com/YashMalviya01/AERIQ-AWS-Data-Engineering.git

cd AERIQ-AWS-Data-Engineering
```

### Configure Python

```bash
uv python install 3.12

uv sync --locked --python 3.12
```

### Run Backend Linting

```bash
uv run --no-sync ruff check src tests
```

### Run Isolated Backend Tests

```bash
SPARK_LOCAL_IP=127.0.0.1 \
AWS_EC2_METADATA_DISABLED=true \
AWS_DEFAULT_REGION=ap-southeast-2 \
AWS_ACCESS_KEY_ID=testing \
AWS_SECRET_ACCESS_KEY=testing \
AWS_SESSION_TOKEN=testing \
AWS_ENDPOINT_URL=http://127.0.0.1:9 \
uv run --no-sync python scripts/local/run_pytest.py tests/unit -q
```

The AWS values above are dummy test values, not deployment
credentials.

### Validate Lambda Packaging

```bash
uv run --no-sync python scripts/local/package_lambdas.py \
  --output /tmp/aeriq-build
```

### Validate Infrastructure

```bash
uv run --no-project --python 3.12 \
  --with cfn-lint==1.64.0 \
  python scripts/local/validate_infrastructure.py
```

### Configure the Frontend

```bash
cd frontend

npm ci
```

Create a local frontend environment file using the repository's
environment example.

```bash
cp .env.example .env.local
```

Configure the API and Cognito application values for the
intended environment.

Never place provider API keys or AWS secret credentials in
frontend environment variables.

### Run Frontend Quality Checks

```bash
npm run lint

npm run typecheck

npm test

npm run build
```

### Start Local Frontend

```bash
npm run dev
```

The Vite development server is normally available at:

http://localhost:5173

A configured API and Cognito environment is required for full
live-data and authentication functionality.

---

## 22. Implementation Journey

The project was developed incrementally through the following
engineering phases.

| Phase | Implementation |
|---|---|
| 01 | Development environment and repository initialization |
| 02 | AWS architecture and infrastructure planning |
| 03 | Aviation provider integration |
| 04 | DynamoDB quota management |
| 05 | S3 staging and asynchronous SQS ingestion |
| 06 | Consumer validation and Bronze persistence |
| 07 | Silver data normalization |
| 08 | Athena SQL processing |
| 09 | Gold dimensional data modelling |
| 10 | Data quality and processing reconciliation |
| 11 | Step Functions orchestration |
| 12 | CloudWatch monitoring and SNS notifications |
| 13 | REST API and Cognito authorization |
| 14 | Validated analytical snapshot publication |
| 15 | React aviation intelligence dashboard |
| 16 | Route intelligence and publication safeguards |
| 17 | Production frontend deployment |
| 18 | Automated CI and quality validation |
| 19 | Documentation and project closeout |

Detailed implementation records are maintained in
[docs/implementation](docs/implementation/).

---

## 23. Engineering Decisions and Trade-offs

| Decision | Rationale |
|---|---|
| SQS-based ingestion | Asynchronous processing without persistent streaming infrastructure |
| S3 claim-check pattern | Support large payloads and lightweight messages |
| Athena SQL processing | Serverless analytical transformations |
| Medallion architecture | Separate source preservation from analytical consumption |
| Dimensional modelling | Consistent analytical datasets and reusable business metrics |
| Snapshot-based API | Predictable dashboard serving costs |
| Administrator-only refresh | Control provider requests and AWS processing expenditure |
| DynamoDB execution locking | Prevent overlapping pipeline runs |
| Vercel frontend hosting | Independent frontend delivery and deployment |
| Infrastructure as Code | Repeatable and version-controlled cloud configuration |

---

## 24. Limitations and Responsible Usage

- AERIQ represents sampled aviation activity across 20 monitored
  regions, not exhaustive worldwide aircraft coverage.
- Dashboard freshness depends on the latest successful
  administrator-triggered pipeline execution.
- Provider availability, quotas and usage permissions influence
  the available analytical datasets.
- Route network observations do not establish the current
  origin or destination of every tracked aircraft.
- Aircraft trajectories depend on available source observations.
- Missing or restricted metrics are represented as unavailable
  rather than fabricated values.
- The platform does not provide certified air traffic control,
  flight navigation or aviation safety services.
- AWS deployment configuration and environment-specific
  parameters must be reviewed before reproducing the
  infrastructure in another account.

AERIQ is an engineering portfolio and analytical demonstration,
not an operational aviation surveillance system.

---

## 25. Data and Asset Attribution

- ADS-B.lol — aviation observations.
- OurAirports — airport reference datasets.
- AirLabs — configured route and enrichment integration.
- Wikimedia Commons — Earth visualization texture, with
  attribution maintained in the frontend Earth asset directory.
- AWS — cloud infrastructure and managed services.

Third-party datasets and assets remain subject to their
respective licences and usage terms.

Repository access does not grant additional rights to
redistribute third-party aviation data.

---

## 26. Author

### Yash Malviya

Artificial Intelligence and Data Science

Data Engineering | Cloud Computing | Analytics | AI

**GitHub:** [YashMalviya01](https://github.com/YashMalviya01)

---

<div align="center">

## AERIQ

**Engineering the intelligence behind aviation data.**

Built with Python, SQL, AWS and React.

[Explore the Live Platform](https://frontend-tv5r.vercel.app)

</div>
