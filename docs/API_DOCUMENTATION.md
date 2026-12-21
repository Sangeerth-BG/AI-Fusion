# API reference

Interactive OpenAPI: <http://localhost:8000/docs>. All application endpoints are under `/api/v1`. `/health` returns 200 with database/migration readiness or 503 if unavailable/unmigrated.

| Area | Endpoints |
| --- | --- |
| Auth | POST `/auth/login`, POST `/auth/logout`, GET `/auth/me`, POST `/auth/change-password` |
| Dashboard | GET `/dashboard/summary`, `/dashboard/attack-distribution`, `/dashboard/network-trends`, `/dashboard/recent-alerts` |
| Network | GET `/network/datasets`, `/network/features?model_id=UUID`, POST `/network/predict`, POST `/network/predict-batch`, GET `/network/events`, `/network/events/{id}`, `/network/predictions`, `/network/predictions/{id}` |
| Models | GET `/models?dataset=...`, `/models/{id}`, `/models/{id}/metrics`, `/models/{id}/features`; PATCH `/models/{id}/status` |
| Alerts | GET `/alerts`, `/alerts/{id}`; PATCH `/alerts/{id}/status` |
| Admin | GET/POST `/admin/users`; PATCH `/admin/users/{id}`; GET `/admin/roles`; PATCH `/admin/roles/{id}`; GET `/admin/audit-logs` |

## Authentication and permissions

Login body: `{"identifier":"username-or-email","password":"your-password"}`. The response is a public profile, not a bearer token. JWT cookies are HttpOnly/SameSite Strict. Authenticated mutations require `X-CSRF-Token` matching the JWT-bound value in the `fusion_csrf` cookie. The frontend sends this automatically. Login and mutations reject unconfigured Origin headers. Logout and password changes revoke all prior account sessions. Rate limits persist by IP in PostgreSQL with an advisory transaction lock.

Administrator can manage users/roles/models/audit and all analysis. Security Analyst can read dashboards/models/network/alerts, run predictions and update alert statuses. Viewer can only read. Permission dependencies enforce this on the server. Unknown permissions are rejected; administrator permissions remain fixed for recovery. An administrator cannot deactivate or reassign their own access through the UI/API.

## Prediction contracts

Single: JSON `{"model_id":"UUID","dataset_name":"synthetic_demo","features":{"flow_duration":1.2,"...":"follow model schema"}}`. Retrieve the complete actual schema first. This illustration is not a complete valid fixture. Unexpected/target keys, missing features, nonfinite numeric values and dataset/model mismatch fail validation.

Batch: multipart fields `model_id`, `dataset_name`, and `file` (UTF-8 `.csv`). Exact normalized feature headers are required. Optional ground-truth and approved source metadata columns are retained separately. Limits come from `MAX_UPLOAD_BYTES` and `MAX_BATCH_ROWS`; oversized request bodies are also bounded. Filename contents are never used as server paths. Every accepted row is persisted atomically with its prediction, qualifying alert and audit record. A failed batch persists no partial records.

Results include prediction/network IDs, predicted label, uncalibrated scores, risk, inference time, SHAP status/contributions, event provenance and optional alert. `class_probabilities` is a conventional storage name for uncalibrated class score outputs, not independently verified attack probabilities.

## Lists, filters and errors

Paginated lists accept `page` (>=1) and `page_size` (1..100). Responses use `items`, `total`, `page`, `page_size`. Search strings are bounded; network events also filter by `dataset`; alerts filter by `status` and `severity`; audit search filters action. Models have a dataset filter. Summary counts refer to distinct events for normal/malicious categories, active statuses are Open/Investigating, and trends use ingestion date.

Errors: `{"error":{"message":"...","details":null,"request_id":"..."}}`. Common statuses: 401 expired/missing auth, 403 insufficient permission/CSRF, 404 unknown record, 409 conflict/inactive model, 413 upload size, 422 invalid input, 429 login rate limit, 503 unavailable database/model. Validation errors omit rejected input values to avoid leaking passwords. Internal errors expose no SQL, secrets or tracebacks. HTTP request logs contain method/path/status/duration/request ID only.
