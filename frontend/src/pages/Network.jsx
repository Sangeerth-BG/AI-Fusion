import { Download, Play, Upload } from 'lucide-react';
import { useEffect, useState } from 'react';
import { api, errorMessage } from '../services/api';
import { useApi } from '../hooks/useApi';
import { useAuth } from '../context/AuthContext';
import { Badge, DataTable, Empty, ErrorBox, Loading, Modal, PageTitle, Pagination, Panel, date, percent } from '../components/UI';
import PredictionResult from '../components/PredictionResult';

export function FeatureFields({schema, values, setValues}) {
  return <div className="feature-grid">{schema.map(field => <label key={field.name}>{field.name.replaceAll('_', ' ')}{field.type === 'categorical' ? <select required value={values[field.name] ?? ''} onChange={e => setValues(v => ({...v, [field.name]: e.target.value}))}><option value="">Select value</option>{field.categories?.map(c => <option key={c} value={c}>{c}</option>)}</select> : <input type="number" step="any" required value={values[field.name] ?? ''} onChange={e => setValues(v => ({...v, [field.name]: e.target.value}))} placeholder="Enter numeric value"/>}</label>)}</div>;
}

export default function Network() {
  const {can} = useAuth();
  const [dataset, setDataset] = useState('cicids2017');
  const [modelId, setModelId] = useState('');
  const [values, setValues] = useState({});
  const [tab, setTab] = useState('csv');
  const [file, setFile] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [results, setResults] = useState(null);
  const [selected, setSelected] = useState(null);
  const [revision, setRevision] = useState(0);
  const [page, setPage] = useState(1);
  const models = useApi(`/models?dataset=${dataset}`);
  const history = useApi(`/network/predictions?page=${page}`, revision);
  const model = models.data?.find(m => m.model_id === modelId);
  const schema = model?.feature_schema || [];
  useEffect(() => {setModelId(''); setValues({}); setResults(null); setError('');}, [dataset]);
  useEffect(() => {setValues({}); setResults(null);}, [modelId]);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError(''); setResults(null);
    try {
      if (tab === 'manual') {
        const features = Object.fromEntries(schema.map(f => [f.name, f.type === 'number' ? Number(values[f.name]) : values[f.name]]));
        const {data} = await api.post('/network/predict', {model_id: modelId, dataset_name: dataset, features});
        setResults([data]);
      } else {
        const body = new FormData(); body.append('file', file); body.append('model_id', modelId); body.append('dataset_name', dataset);
        const {data} = await api.post('/network/predict-batch', body); setResults(data.items);
      }
      setRevision(v => v + 1); setPage(1);
    } catch (e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  function template() {
    const blob = new Blob([schema.map(f => f.name).join(',') + '\n'], {type: 'text/csv'});
    const url = URL.createObjectURL(blob); const link = document.createElement('a'); link.href = url; link.download = `${dataset}_headers.csv`; link.click(); URL.revokeObjectURL(url);
  }
  return <><PageTitle title="Network intrusion detection" description="Analyze network flows using a compatible, locally trained model."/><div className="two-column"><Panel title="Configure analysis" subtitle="Select a dataset and model before submitting evidence"><div className="form-stack"><label>Dataset<select value={dataset} onChange={e => setDataset(e.target.value)}><option value="cicids2017">CICIDS2017 · microseconds</option><option value="unsw_nb15">UNSW-NB15 · seconds</option><option value="synthetic_demo">Synthetic demonstration · seconds</option></select></label><label>Trained model<select value={modelId} onChange={e => setModelId(e.target.value)} disabled={models.loading}><option value="">Select a compatible model</option>{models.data?.filter(m => m.is_active).map(m => <option key={m.model_id} value={m.model_id}>{m.algorithm} · {m.classification_type} · {m.model_version}</option>)}</select></label><ErrorBox message={models.error}/>{models.loading && <Loading/>}{!models.loading && !models.data?.some(m => m.is_active) && <Empty title="Model unavailable" text="Train and register a model for this dataset. Predictions will be available after registration."/>}{dataset === 'synthetic_demo' && <div className="demo-banner">DEMONSTRATION ONLY · Synthetic fixtures are not official dataset records.</div>}{model && <div className="model-facts"><span>{schema.length} features</span><span>{model.class_labels.length} classes</span><span>{model.training_parameters.development_sample ? 'Sampled development training' : 'No row sampling configured'}</span></div>}</div></Panel>
    <Panel title="Submit network evidence" subtitle="Features must follow the selected model's schema"><div className="tabs"><button className={tab === 'csv' ? 'active' : ''} onClick={() => setTab('csv')}>CSV upload</button><button className={tab === 'manual' ? 'active' : ''} onClick={() => setTab('manual')}>Manual input</button></div><ErrorBox message={error}/>{!can('network:predict') ? <Empty title="Read-only access" text="Ask an administrator for Security Analyst access to run inference."/> : !model ? <Empty title="Choose a model to begin" text="Each model has its own feature contract and preprocessing pipeline."/> : <form onSubmit={submit}>{tab === 'csv' ? <><label className="upload-zone"><Upload size={28}/><strong>{file?.name || 'Choose a network-flow CSV'}</strong><span>UTF-8 CSV · server enforces configured file and row limits</span><input aria-label="Network CSV file" type="file" accept=".csv,text/csv" required onChange={e => setFile(e.target.files[0])}/></label><p className="subtle">Label columns are retained as ground truth and excluded from inference. Missing cell values use the training-fitted imputer. Missing headers are rejected.</p><button type="button" className="text-button" onClick={template}><Download size={15}/>Download feature headers</button></> : <FeatureFields schema={schema} values={values} setValues={setValues}/>}<button className="button primary mt-4" disabled={busy || !modelId || (tab === 'csv' && !file)}><Play size={16}/>{busy ? 'Analyzing flows and SHAP contributions…' : 'Run intrusion analysis'}</button></form>}</Panel></div>
    {results && <Panel title="Analysis results" subtitle={`${results.length} prediction${results.length === 1 ? '' : 's'} persisted with associated evidence`}>{results.length === 1 ? <PredictionResult result={results[0]}/> : <DataTable items={results} onSelect={setSelected} columns={[{key: 'predicted_label', label: 'Predicted category'}, {key: 'confidence_score', label: 'Model score', render: r => percent(r.confidence_score)}, {key: 'risk_score', label: 'Triage risk / 100'}, {key: 'is_simulated', label: 'Provenance', render: r => <Badge tone={r.is_simulated ? 'orange' : 'blue'}>{r.is_simulated ? 'Demo' : 'Dataset upload'}</Badge>}]}/>}</Panel>}
    <Panel title="Prediction history" subtitle="Stored inference results across permitted network models"><ErrorBox message={history.error}/>{history.loading ? <Loading/> : <><DataTable items={history.data?.items} onSelect={async r => {try {const {data} = await api.get(`/network/predictions/${r.prediction_id}`); setSelected(data);} catch(e) {setError(errorMessage(e));}}} columns={[{key: 'predicted_at', label: 'Predicted at', render: r => date(r.predicted_at)}, {key: 'predicted_label', label: 'Category'}, {key: 'confidence_score', label: 'Model score', render: r => percent(r.confidence_score)}, {key: 'risk_score', label: 'Risk / 100'}, {key: 'inference_time_ms', label: 'Inference ms', render: r => r.inference_time_ms.toFixed(2)}]}/><Pagination data={history.data} page={page} setPage={setPage}/></>}</Panel>
    {selected && <Modal title="Prediction evidence" onClose={() => setSelected(null)}><PredictionResult result={selected}/></Modal>}
  </>;
}
