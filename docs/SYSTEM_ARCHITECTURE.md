# System architecture

```mermaid
flowchart LR
    Analyst[Administrator / analyst / viewer] --> UI[React + Vite + Bootstrap]
    UI -->|HTTP-only session + CSRF header| API[FastAPI routers]
    API --> Guard[JWT and permission dependencies]
    Guard --> Service[Authentication / detection / risk services]
    Service --> Repo[SQLAlchemy repositories and transactions]
    Repo --> DB[(PostgreSQL)]
    Service --> Engine[Trusted model inference]
    Engine --> Pipeline[Training-fitted preprocessing]
    Pipeline --> Tree[Random Forest / XGBoost]
    Tree --> SHAP[SHAP TreeExplainer]
    Files[Official CSVs / labelled synthetic fixtures] --> Prep[Dataset-specific preparation CLI]
    Prep --> Splits[Saved train / validation / test splits]
    Splits --> Training[Offline training and held-out evaluation]
    Training --> Artifacts[Local artifact + checksum + metadata]
    Artifacts -->|local admin CLI registration| DB
    Artifacts --> Engine
```

## Prediction data flow

```mermaid
sequenceDiagram
    participant U as Analyst browser
    participant A as API
    participant M as Model/SHAP
    participant D as PostgreSQL
    U->>A: Login (JSON)
    A->>D: Validate user, rate limit, audit
    A-->>U: HttpOnly JWT cookie + CSRF cookie
    U->>A: Selected dataset/model and CSV or manual features
    A->>D: Authorize permission, load registry
    A->>A: Validate headers/values; remove ground truth from model inputs
    A->>M: Apply training-fitted transforms and classify
    M-->>A: Class, uncalibrated scores, actual SHAP contributions
    A->>A: Apply category/evidence risk policy
    A->>D: Atomic event, prediction, qualifying alert and audit insert
    A-->>U: Persisted result and evidence
    U->>A: Refresh dashboard
    A->>D: Aggregate stored records
    A-->>U: Actual counts and distributions
```

## Boundaries

Backend authorization is authoritative. Browser permissions only hide unavailable controls. JWTs are never stored in localStorage. A database token version revokes every existing session on logout, password changes or administrative access changes. CORS and Origin checks accompany SameSite cookies and JWT-bound CSRF headers.

Training occurs in CLI processes, not API workers. Joblib deserialization is privileged: artifacts must be generated locally under the trusted model root, have a matching registry checksum, and be registered through the local CLI. A checksum detects accidental alteration; it does not make untrusted code safe.

The API and training share feature contracts. Dataset adapters never merge incompatible schemas. Database facts are separated from file-based training data. Unified alert provenance leaves room for later modules through migrations, without implementing those modules now.
