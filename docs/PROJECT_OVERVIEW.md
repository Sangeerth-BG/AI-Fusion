# Project overview

**AI-SHIELD Fusion: An Explainable AI-Based Unified Cybersecurity and Financial Threat Intelligence Platform.**

This implementation covers the 40% third-semester milestone of a final-year MCA project specialising in Cybersecurity and Ethical Hacking. Financial analysis and the other fourth-semester functions are reserved for later work.

## Problem and objectives

Network datasets contain many measurements that are difficult for an analyst to review manually. A classifier can prioritise suspicious flows, but its score alone is insufficient evidence. The application connects prediction, feature contributions, risk policy and investigation history in one permission-controlled workspace.

Objectives: secure access, retain input provenance, avoid feature/label leakage, compare tree classifiers on the same test data, explain individual predictions with SHAP, persist results in PostgreSQL, and provide an auditable alert workflow.

## Scope

Phase 1 (10%): modular backend/frontend, PostgreSQL schema/migration and configuration. Phase 2 (10%): authentication, roles, dashboards and administration. Phase 3 (5%): separate CICIDS2017 and UNSW-NB15 adapters and synthetic fixtures. Phase 4 (15%): Random Forest/XGBoost training, evaluation, model registry, inference, SHAP and alerts.

Inputs are public dataset CSV files and manually supplied flow measurements. This is offline, defensive analysis. It does not capture traffic, scan networks, exploit systems or assert that predicted attacks are proven incidents.

## Limitations

Official dataset availability, local PostgreSQL and dependency installation determine which checks can run. Synthetic fixtures only verify software plumbing. Data drift, uncalibrated scores and random holdouts without source flow metadata limit real-world generalisation. Full CSV loading requires enough RAM. Batch inference calculates individual SHAP explanations and can be slow. See the implementation status for current execution evidence.
