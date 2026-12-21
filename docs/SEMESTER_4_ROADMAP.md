# Semester IV roadmap (reserved 60%)

The third-semester code implements only the network intelligence foundation. The following are future work and have no working pages or tables now:

| Workstream | Future implementation |
| --- | --- |
| Financial threats | IBM AMLSim ingestion, financial accounts/transactions and separate schema/model adapters |
| Behaviour analytics | Authentication-event ingestion and Isolation Forest with meaningful baselines |
| Cross-domain correlation | Entity relationships, evidence and NetworkX correlation services |
| Advanced explanations | Dedicated explanation records, richer reference distributions and calibration studies |
| AI cybersecurity copilot | Gemini/Ollama-backed grounded investigation conversations with explicit provenance |
| Incident management | Incidents, linked alerts, investigation notes and controlled workflows |
| Real-time ingestion | Event queues, WebSocket monitoring and ingestion backpressure |
| Reporting/deployment | PDF/CSV reporting, HTTPS, separate DB runtime role, production hosting and monitoring |

Potential tables: financial_accounts, financial_transactions, authentication_events, prediction_explanations, entity_relationships, incidents, incident_alerts, correlation_evidence, investigation_notes, copilot_conversations, copilot_messages and application_settings. Introduce them with reviewed migrations only when their workflows exist.

Reuse role dependencies, repository transactions, provenance fields, frontend components and unified alert policy interfaces. Evolve prediction/event references intentionally when additional event types arrive. Do not prematurely add empty tables or pretend disabled navigation implements these modules.
