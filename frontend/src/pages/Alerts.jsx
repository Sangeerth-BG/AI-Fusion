import { useState } from 'react';
import { Search } from 'lucide-react';
import { useApi } from '../hooks/useApi';
import { useAuth } from '../context/AuthContext';
import { api, errorMessage } from '../services/api';
import { Badge, DataTable, ErrorBox, KeyValues, Loading, Modal, PageTitle, Pagination, Panel, date } from '../components/UI';

export default function Alerts() {
  const {can} = useAuth();
  const [page, setPage] = useState(1), [search, setSearch] = useState(''), [status, setStatus] = useState(''), [severity, setSeverity] = useState('');
  const [selected, setSelected] = useState(null), [nextStatus, setNextStatus] = useState(''), [error, setError] = useState(''), [busy, setBusy] = useState(false), [revision, setRevision] = useState(0);
  const [source, setSource] = useState('');
  const query = new URLSearchParams({page, search, ...(source && {source_module:source}), ...(status && {status}), ...(severity && {severity})});
  const records = useApi(`/alerts?${query}`, revision);
  function filter(setter, value) {setter(value); setPage(1);}
  async function update() {
    setBusy(true); setError('');
    try { const {data} = await api.patch(`/alerts/${selected.alert_id}/status`, {status: nextStatus}); setSelected(data); setRevision(r => r + 1); }
    catch(e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  return <><PageTitle title="Security alerts" description="Investigate policy-qualified predictions and record your triage decisions."/><Panel title="Alert queue" subtitle="Potential threats, prioritised by documented category and evidence rules"><div className="toolbar"><label className="search"><Search size={17}/><input aria-label="Search alerts" value={search} onChange={e => filter(setSearch, e.target.value)} placeholder="Search attack category or title…"/></label><select aria-label="Filter by module" value={source} onChange={e => filter(setSource,e.target.value)}><option value="">All modules</option><option value="network">Network Intrusion Detection</option><option value="uba">User Behaviour Analytics</option></select><select aria-label="Filter by status" value={status} onChange={e => filter(setStatus, e.target.value)}><option value="">All statuses</option>{['Open', 'Investigating', 'Resolved', 'False Positive'].map(v => <option key={v}>{v}</option>)}</select><select aria-label="Filter by severity" value={severity} onChange={e => filter(setSeverity, e.target.value)}><option value="">All severities</option>{['Critical', 'High', 'Medium', 'Low'].map(v => <option key={v}>{v}</option>)}</select></div><ErrorBox message={records.error}/>{records.loading ? <Loading/> : <><DataTable items={records.data?.items} onSelect={item => {setSelected(item); setNextStatus(item.status); setError('');}} columns={[{key: 'alert_id', label: 'Alert ID', render: a => <code title={a.alert_id}>{a.alert_id.slice(0, 8)}</code>}, {key: 'alert_type', label: 'Attack category'}, {key: 'severity', label: 'Severity', render: a => <Badge>{a.severity}</Badge>}, {key: 'risk_score', label: 'Risk / 100'}, {key: 'created_at', label: 'Created', render: a => date(a.created_at)}, {key: 'status', label: 'Status', render: a => <Badge>{a.status}</Badge>}, {key: 'evidence', label: 'Provenance', render: a => <Badge tone={a.evidence.is_simulated ? 'orange' : 'muted'}>{a.evidence.is_simulated ? 'Synthetic demo' : a.source_module === 'uba' ? 'Live authentication' : 'Network evidence'}</Badge>}]}/><Pagination data={records.data} page={page} setPage={setPage}/></>}</Panel>{selected && <Modal title={selected.title} onClose={() => setSelected(null)}>{selected.evidence.is_simulated && <div className="demo-banner">SYNTHETIC DEMONSTRATION ALERT</div>}<p>{selected.description}</p><Badge>{selected.severity}</Badge>{can('alerts:update') && <div className="toolbar mt-4"><label>Alert status<select value={nextStatus} onChange={e => setNextStatus(e.target.value)}>{['Open', 'Investigating', 'Resolved', 'False Positive'].map(v => <option key={v}>{v}</option>)}</select></label><button className="button primary" disabled={busy} onClick={update}>{busy ? 'Saving…' : 'Update status'}</button></div>}<ErrorBox message={error}/><KeyValues data={selected}/></Modal>}</>;
}
