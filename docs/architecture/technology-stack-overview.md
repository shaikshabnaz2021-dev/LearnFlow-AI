# Technology Stack Overview — LearnFlow AI

- **Status:** Wave 0.2
- **Detail spec:** `docs/spec/02-TECH-STACK.md`
- **ADRs:** `docs/adr/ADR-001` … `ADR-014`

## Layer diagram

```mermaid
flowchart TB
    subgraph "Presentation (thin client)"
        ST[Streamlit App<br/>ECS Fargate service]
    end

    subgraph "API Layer"
        FA[FastAPI Application<br/>ECS Fargate service<br/>OpenAPI contract]
    end

    subgraph "Application Layer (in FastAPI process)"
        UC[Use Cases]
        AG[LangGraph Agent Graphs<br/>Knowledge · Memory · Tutor<br/>Visual · Application]
        SK[Versioned Agent Skills]
    end

    subgraph "Domain Layer (in FastAPI process)"
        FSRS[FSRS Scheduler]
        SC[Study Coach<br/>deterministic]
        ME[Usage Metering]
        BL[Billing Rules]
    end

    subgraph "Infrastructure Layer (adapters)"
        MG[ModelGateway<br/>OpenAI · Ollama]
        SQS[SQS Workers<br/>ingest · ai jobs]
        S3A[S3 Adapter]
        DBA[SQLAlchemy<br/>+ pgvector]
    end

    subgraph "AWS"
        RDS[(RDS PostgreSQL<br/>+ pgvector<br/>+ FTS)]
        S3[(S3 private buckets)]
        SQS2[SQS Queues<br/>+ DLQs]
        EB[EventBridge<br/>scheduled triggers]
        COG[Cognito<br/>candidate]
        SM[Secrets Manager]
        CW[CloudWatch<br/>+ OTel]
    end

    ST -->|HTTPS API calls| FA
    FA --> UC --> AG --> SK
    FA --> FSRS & SC & ME & BL
    SK --> MG
    FA --> DBA --> RDS
    FA --> S3A --> S3
    FA --> SQS2
    SQS --> RDS & S3 & MG
    EB --> SQS2
    FA -->|JWT verify| COG
    MG --> SM
    FA & SQS --> CW
```

## Module layout (source tree shape)

```
src/
  api/            # FastAPI routes, request/response schemas
  application/    # Use cases, agent orchestration wiring
  domain/         # Entities, value objects, deterministic services
    fsrs/         # FSRS algorithm implementation
    scheduling/   # Study Coach timetable engine
    metering/     # Usage metering
    billing/      # Billing rule enforcement
  infrastructure/ # Adapters (DB, S3, SQS, ModelGateway, Cognito)
  skills/         # Versioned Agent Skills (each in its own subfolder)
  workers/        # SQS consumer runners
  shared/         # Cross-cutting: logging, tracing, config

streamlit_app/    # Thin Streamlit presentation layer
  pages/
  components/

alembic/          # DB migrations
terraform/        # IaC
.github/workflows/ # CI/CD
tests/
```

**Constraint enforced in CI:** `streamlit_app/` may import only `src/api/client/` (the generated API client) and `streamlit`. Direct import of `src/domain/` or `src/infrastructure/` from Streamlit is a build failure.
