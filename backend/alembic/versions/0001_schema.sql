CREATE TABLE users (
 user_id UUID PRIMARY KEY, username VARCHAR(80) NOT NULL UNIQUE, email VARCHAR(254) NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, full_name VARCHAR(160) NOT NULL, is_active BOOLEAN NOT NULL,
 created_at TIMESTAMPTZ NOT NULL DEFAULT now(), updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 last_login TIMESTAMPTZ, token_version INTEGER NOT NULL
);
CREATE TABLE roles (
 role_id UUID PRIMARY KEY, role_name VARCHAR(80) NOT NULL UNIQUE, description TEXT NOT NULL,
 permissions JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ix_users_lower_username ON users(lower(username));
CREATE UNIQUE INDEX ix_users_lower_email ON users(lower(email));
CREATE TABLE user_roles (
 id UUID PRIMARY KEY, user_id UUID NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
 role_id UUID NOT NULL REFERENCES roles(role_id) ON DELETE CASCADE, assigned_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 UNIQUE(user_id, role_id)
);
CREATE INDEX ix_user_roles_user_id ON user_roles(user_id);
CREATE INDEX ix_user_roles_role_id ON user_roles(role_id);
CREATE TABLE network_events (
 network_id UUID PRIMARY KEY, source_ip INET, destination_ip INET,
 source_port INTEGER CHECK(source_port IS NULL OR source_port BETWEEN 0 AND 65535),
 destination_port INTEGER CHECK(destination_port IS NULL OR destination_port BETWEEN 0 AND 65535),
 protocol VARCHAR(32), flow_duration DOUBLE PRECISION CHECK(flow_duration IS NULL OR flow_duration >= 0),
 duration_unit VARCHAR(32) NOT NULL,
 total_fwd_packets BIGINT CHECK(total_fwd_packets IS NULL OR total_fwd_packets >= 0),
 total_bwd_packets BIGINT CHECK(total_bwd_packets IS NULL OR total_bwd_packets >= 0),
 flow_bytes_per_second DOUBLE PRECISION, flow_packets_per_second DOUBLE PRECISION,
 syn_flag_count INTEGER, ack_flag_count INTEGER, raw_features JSONB NOT NULL, actual_label VARCHAR(100),
 dataset_source VARCHAR(40) NOT NULL, ingestion_source VARCHAR(40) NOT NULL, is_simulated BOOLEAN NOT NULL,
 event_timestamp TIMESTAMPTZ, created_at TIMESTAMPTZ NOT NULL DEFAULT now(), uploaded_by UUID REFERENCES users(user_id)
);
CREATE INDEX ix_network_events_dataset_source ON network_events(dataset_source);
CREATE INDEX ix_network_events_event_timestamp ON network_events(event_timestamp);
CREATE INDEX ix_network_events_uploaded_by ON network_events(uploaded_by);
CREATE INDEX ix_network_events_created_at ON network_events(created_at);
CREATE TABLE model_registry (
 model_id UUID PRIMARY KEY, model_name VARCHAR(160) NOT NULL, algorithm VARCHAR(40) NOT NULL,
 dataset_name VARCHAR(40) NOT NULL, model_version VARCHAR(80) NOT NULL, classification_type VARCHAR(20) NOT NULL,
 artifact_path TEXT NOT NULL, artifact_checksum VARCHAR(64) NOT NULL, feature_schema JSONB NOT NULL,
 class_labels JSONB NOT NULL, training_parameters JSONB NOT NULL, evaluation_metrics JSONB NOT NULL,
 training_records BIGINT NOT NULL, testing_records BIGINT NOT NULL, training_duration DOUBLE PRECISION NOT NULL,
 trained_at TIMESTAMPTZ NOT NULL DEFAULT now(), is_active BOOLEAN NOT NULL, model_status VARCHAR(40) NOT NULL,
 UNIQUE(dataset_name, algorithm, classification_type, model_version)
);
CREATE INDEX ix_model_registry_dataset_name ON model_registry(dataset_name);
CREATE TABLE model_predictions (
 prediction_id UUID PRIMARY KEY, model_id UUID NOT NULL REFERENCES model_registry(model_id),
 network_id UUID NOT NULL REFERENCES network_events(network_id), predicted_label VARCHAR(100) NOT NULL,
 confidence_score DOUBLE PRECISION CHECK(confidence_score IS NULL OR confidence_score BETWEEN 0 AND 1),
 risk_score DOUBLE PRECISION CHECK(risk_score IS NULL OR risk_score BETWEEN 0 AND 100),
 score_type VARCHAR(60) NOT NULL, class_probabilities JSONB, explanation JSONB,
 inference_time_ms DOUBLE PRECISION NOT NULL, predicted_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_model_predictions_model_id ON model_predictions(model_id);
CREATE INDEX ix_model_predictions_network_id ON model_predictions(network_id);
CREATE INDEX ix_model_predictions_predicted_label ON model_predictions(predicted_label);
CREATE INDEX ix_model_predictions_predicted_at ON model_predictions(predicted_at);
CREATE TABLE security_alerts (
 alert_id UUID PRIMARY KEY, prediction_id UUID NOT NULL UNIQUE REFERENCES model_predictions(prediction_id),
 source_module VARCHAR(40) NOT NULL, alert_type VARCHAR(100) NOT NULL, title VARCHAR(200) NOT NULL,
 description TEXT NOT NULL, severity VARCHAR(20) NOT NULL CHECK(severity IN ('Low','Medium','High','Critical')),
 risk_score DOUBLE PRECISION CHECK(risk_score IS NULL OR risk_score BETWEEN 0 AND 100), evidence JSONB NOT NULL,
 status VARCHAR(30) NOT NULL CHECK(status IN ('Open','Investigating','Resolved','False Positive')),
 assigned_to UUID REFERENCES users(user_id), created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
 updated_at TIMESTAMPTZ NOT NULL DEFAULT now(), resolved_at TIMESTAMPTZ
);
CREATE INDEX ix_security_alerts_severity ON security_alerts(severity);
CREATE INDEX ix_security_alerts_status ON security_alerts(status);
CREATE INDEX ix_security_alerts_created_at ON security_alerts(created_at);
CREATE TABLE audit_logs (
 log_id UUID PRIMARY KEY, user_id UUID REFERENCES users(user_id), action VARCHAR(80) NOT NULL,
 resource_type VARCHAR(80) NOT NULL, resource_id VARCHAR(100), ip_address INET,
 status VARCHAR(30) NOT NULL, details JSONB NOT NULL, created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX ix_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX ix_audit_logs_action ON audit_logs(action);
CREATE INDEX ix_audit_logs_login_rate ON audit_logs(ip_address, created_at) WHERE action = 'auth.login' AND status = 'failure';
