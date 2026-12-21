# Semester III demonstration guide

## Preflight

Read the status report before presenting. Confirm PostgreSQL/migrations, provisioned credentials and two running local servers. Use only recorded actual results. If official data is absent, explicitly introduce the demonstration as synthetic software validation.

Generate the sample CSV, prepare a multiclass demo split, train RF and XGBoost and register their metadata using the README commands. The workflow must use actual model artifacts. No random prediction fallback is available.

## Walkthrough

1. Sign in as administrator. Explain the HttpOnly session, Argon2 hash and default role separation.
2. Show the initial dashboard. Empty or zero values are accurate until evidence has been stored.
3. Open Model Evaluation. Select the **synthetic_demo** model and point out the demonstration banner, version, split strategy, training/test counts, confusion matrix, per-class recall and errors. Compare algorithms trained on the same prepared splits.
4. Open Intrusion Detection. Select Synthetic demonstration and the trained RF model. Upload the generated sample CSV (300 rows by default, within the default 500-row batch limit). Explain the explicit size/row limit rather than increasing it without need.
5. Inspect an actual malicious prediction's score, category/evidence risk policy, SHAP positive/negative contributions and disclaimer. Explain that SHAP does not prove causation.
6. Enter a manual flow using the dynamic schema. Sample fields: duration 3 seconds, forward packets 40, backward packets 25, rate 21.6667 packets/second, protocol tcp. The classifier determines the actual result; do not promise a fixed label.
7. Check Network History: provenance, labels, associated prediction IDs/alert IDs and raw features. Missing source IPs remain empty.
8. Open Security Alerts, filter severity/status, inspect evidence and mark a qualifying alert Investigating. Return to Overview to see database-derived counts/distributions/trends.
9. Create a Viewer account. Sign out and sign in as Viewer; demonstrate read-only UI and backend permission rejection for modifications.
10. Return as administrator and show audit entries, user role assignment and model activation/deactivation. A deactivated/unavailable model must give a clear error, not a fabricated prediction.

## Evidence to retain

Save the current implementation status, test outputs, model metadata/metrics, dataset manifest and source provenance privately with the project submission. Exclude passwords, cookies and raw sensitive flow details from screenshots. State any official-dataset, PostgreSQL or browser checks still blocked. Do not describe the Semester IV placeholders as implemented features.
