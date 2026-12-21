import { AlertTriangle, ChevronLeft, ChevronRight, Inbox, LoaderCircle, X } from 'lucide-react';
import { useEffect, useRef } from 'react';

export const pretty = value => value === null || value === undefined ? '—' : typeof value === 'object' ? JSON.stringify(value) : String(value);
export const date = value => value ? new Date(value).toLocaleString() : 'Not available';
export const percent = value => typeof value === 'number' ? `${(value * 100).toFixed(2)}%` : '—';
export function Loading() { return <div className="state" role="status"><LoaderCircle className="spin" size={22}/> Loading data…</div>; }
export function ErrorBox({message}) { return message ? <div className="error-box" role="alert"><AlertTriangle size={18}/><span>{message}</span></div> : null; }
export function Empty({title = 'No records yet', text = 'Stored results will appear here when data is available.'}) { return <div className="state empty"><Inbox size={30}/><strong>{title}</strong><span>{text}</span></div>; }
export function Badge({children, tone}) {
  const color = tone || ({Critical: 'red', High: 'orange', Medium: 'yellow', Low: 'green', Normal: 'green', Open: 'orange', Investigating: 'blue', Resolved: 'green', 'False Positive': 'muted'}[children]) || 'blue';
  return <span className={`badge-pill ${color}`}>{children}</span>;
}
export function PageTitle({eyebrow = 'SECURITY OPERATIONS', title, description, action}) { return <div className="page-title"><div><div className="eyebrow">{eyebrow}</div><h1>{title}</h1><p>{description}</p></div>{action}</div>; }
export function Panel({title, subtitle, action, children, className = ''}) { return <section className={`panel ${className}`}><div className="panel-heading"><div><h2>{title}</h2>{subtitle && <p>{subtitle}</p>}</div>{action}</div>{children}</section>; }
export function DataTable({columns, items = [], onSelect, emptyText}) {
  if (!items.length) return <Empty text={emptyText}/>;
  return <div className="table-wrap"><table><thead><tr>{columns.map(c => <th key={c.key}>{c.label}</th>)}{onSelect && <th>Details</th>}</tr></thead><tbody>{items.map((item, index) => <tr key={item.prediction_id || item.alert_id || item.network_id || item.user_id || item.log_id || item.model_id || index}>{columns.map(c => <td key={c.key}>{c.render ? c.render(item) : pretty(item[c.key])}</td>)}{onSelect && <td><button className="text-button" onClick={() => onSelect(item)} aria-label={`View record ${index + 1}`}>View details</button></td>}</tr>)}</tbody></table></div>;
}
export function Pagination({data, page, setPage}) {
  const pages = Math.max(1, Math.ceil((data?.total || 0) / (data?.page_size || 20)));
  return <div className="pagination-bar"><span>{data?.total || 0} records · Page {page} of {pages}</span><div><button className="icon-button" aria-label="Previous page" disabled={page <= 1} onClick={() => setPage(page - 1)}><ChevronLeft size={18}/></button><button className="icon-button" aria-label="Next page" disabled={page >= pages} onClick={() => setPage(page + 1)}><ChevronRight size={18}/></button></div></div>;
}
export function Modal({title, onClose, children}) {
  const ref = useRef(null);
  useEffect(() => { const previous = document.activeElement; ref.current?.showModal(); return () => {previous?.focus?.();}; }, []);
  return <dialog ref={ref} className="modal-dialog-fusion" onCancel={onClose}><div className="modal-head"><h2>{title}</h2><button className="icon-button" onClick={onClose} aria-label="Close details"><X size={20}/></button></div><div className="modal-content-fusion">{children}</div></dialog>;
}
export function KeyValues({data}) { return <dl className="key-values">{Object.entries(data).map(([key, value]) => <div key={key}><dt>{key.replaceAll('_', ' ')}</dt><dd>{typeof value === 'object' && value !== null ? <pre>{JSON.stringify(value, null, 2)}</pre> : pretty(value)}</dd></div>)}</dl>; }
