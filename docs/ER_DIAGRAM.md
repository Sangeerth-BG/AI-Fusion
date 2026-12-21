# Entity relationship diagram

```mermaid
erDiagram
    USERS ||--o{ USER_ROLES : assigned
    ROLES ||--o{ USER_ROLES : grants
    USERS ||--o{ NETWORK_EVENTS : uploads
    USERS ||--o{ AUDIT_LOGS : performs
    USERS ||--o{ SECURITY_ALERTS : investigates
    NETWORK_EVENTS ||--o{ MODEL_PREDICTIONS : classified
    MODEL_REGISTRY ||--o{ MODEL_PREDICTIONS : produces
    MODEL_PREDICTIONS ||--o| SECURITY_ALERTS : qualifies
    USERS {
      uuid user_id PK
      varchar username UK
      varchar email UK
      text password_hash
      integer token_version
    }
    ROLES {
      uuid role_id PK
      varchar role_name UK
      jsonb permissions
    }
    USER_ROLES {
      uuid id PK
      uuid user_id FK
      uuid role_id FK
    }
    NETWORK_EVENTS {
      uuid network_id PK
      inet source_ip
      inet destination_ip
      varchar duration_unit
      jsonb raw_features
      boolean is_simulated
      uuid uploaded_by FK
    }
    MODEL_REGISTRY {
      uuid model_id PK
      varchar dataset_name
      text artifact_path
      varchar artifact_checksum
      jsonb feature_schema
      jsonb evaluation_metrics
    }
    MODEL_PREDICTIONS {
      uuid prediction_id PK
      uuid model_id FK
      uuid network_id FK
      varchar predicted_label
      float confidence_score
      float risk_score
      jsonb explanation
    }
    SECURITY_ALERTS {
      uuid alert_id PK
      uuid prediction_id FK,UK
      uuid assigned_to FK
      varchar severity
      varchar status
      jsonb evidence
    }
    AUDIT_LOGS {
      uuid log_id PK
      uuid user_id FK
      varchar action
      varchar status
      jsonb details
    }
```

See [database design](DATABASE_DESIGN.md) and the migration SQL for the complete column inventory. Nullable user references permit local provisioning or source records without a user where appropriate; no orphaned prediction/event/model references are accepted.
