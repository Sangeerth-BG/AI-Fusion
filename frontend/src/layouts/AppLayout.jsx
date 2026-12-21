import { Activity, Bell, ChevronRight, CircleHelp, Cpu, Database, Fingerprint, LayoutDashboard, LogOut, Menu, Radar, Settings2, ShieldCheck, UserRound, X } from 'lucide-react';
import { NavLink, Outlet, useLocation } from 'react-router-dom';
import { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { ErrorBox } from '../components/UI';
import { errorMessage } from '../services/api';

const links = [
  ['/', 'Overview', LayoutDashboard, 'dashboard:read'], ['/network', 'Intrusion Detection', Radar, 'network:read'],
  ['/uba', 'User Behaviour Analytics', Fingerprint, 'network:read'],
  ['/alerts', 'Security Alerts', Bell, 'alerts:read'], ['/models', 'Model Evaluation', Cpu, 'models:read'],
  ['/events', 'Network History', Database, 'network:read'], ['/profile', 'My Profile', UserRound],
  ['/admin', 'Administration', Settings2, 'users:manage'],
];
export default function AppLayout() {
  const {user, can, logout} = useAuth();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState('');
  const location = useLocation();
  return <div className="app-shell">
    {open && <button className="sidebar-overlay" aria-label="Close navigation" onClick={() => setOpen(false)}/>}
    <aside className={`sidebar ${open ? 'open' : ''}`}><a className="brand" href="/"><span className="brand-mark"><ShieldCheck size={25}/></span><span>AI-SHIELD<span className="brand-fusion">FUSION <small>THREAT INTELLIGENCE</small></span></span></a><button className="mobile-close icon-button" onClick={() => setOpen(false)} aria-label="Close navigation"><X/></button>
      <div className="workspace-tag"><span className="live-dot"/> SECURITY WORKSPACE</div><div className="nav-label">OPERATIONS</div>
      <nav>{links.filter(([, , , permission]) => !permission || can(permission)).map(([path, label, Icon]) => <NavLink key={path} to={path} end={path === '/'} onClick={() => setOpen(false)}><Icon size={19}/><span>{label}</span><ChevronRight className="nav-chevron" size={14}/></NavLink>)}</nav>
      <div className="sidebar-bottom"><Fingerprint size={24}/><div>Explainable by design<span>Evidence before action.</span></div></div>
    </aside>
    <div className="workspace"><header className="topbar"><div><button className="icon-button mobile-menu" onClick={() => setOpen(true)} aria-label="Open navigation"><Menu size={22}/></button><span className="breadcrumb">Workspace <ChevronRight size={14}/> <strong>{links.find(([path]) => path === location.pathname)?.[1] || 'Operations'}</strong></span></div><div className="topbar-right"><span className="environment"><Activity size={14}/> LOCAL ENVIRONMENT</span><span className="avatar">{user?.full_name?.slice(0, 1)?.toUpperCase()}</span><div className="user-name">{user?.full_name}<small>{user?.roles?.map(r => r.role_name).join(', ')}</small></div><button className="icon-button" aria-label="Sign out" onClick={async () => {try {await logout();} catch (e) {setError(errorMessage(e));}}}><LogOut size={18}/></button></div></header>
      <main><ErrorBox message={error}/><Outlet/></main><footer><span>Defensive analysis · Predictions require investigation <CircleHelp size={13}/></span></footer>
    </div>
  </div>;
}
