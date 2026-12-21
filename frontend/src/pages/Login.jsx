import { ArrowRight, Eye, EyeOff, Fingerprint, Network, ShieldCheck } from 'lucide-react';
import { useState } from 'react';
import { Navigate } from 'react-router-dom';
import { useAuth } from '../context/AuthContext';
import { errorMessage } from '../services/api';
import { ErrorBox } from '../components/UI';

export default function Login() {
  const {user, login} = useAuth();
  const [show, setShow] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  if (user) return <Navigate to="/" replace/>;
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    try { await login(values); } catch (e) { setError(errorMessage(e)); } finally {setBusy(false);}
  }
  return <div className="login-page"><section className="login-story"><div className="brand"><span className="brand-mark"><ShieldCheck size={25}/></span><span>AI-SHIELD<span className="brand-fusion">FUSION</span></span></div><div className="login-story-content"><span className="eyebrow">UNIFIED THREAT INTELLIGENCE</span><h1>A clearer view.<br/><span>A stronger defence.</span></h1><p>Turn network evidence into actionable insights with machine learning and transparent explanations.</p><div className="signal-visual" aria-hidden="true"><div className="orbit orbit-one"/><div className="orbit orbit-two"/><div className="shield-core"><ShieldCheck size={76}/></div><span className="signal-node node-one"><Network size={22}/></span><span className="signal-node node-two"><Fingerprint size={22}/></span><span className="signal-node node-three"><ShieldCheck size={22}/></span></div><div className="login-features"><span><span className="live-dot"/>Network detection</span><span><span className="live-dot"/>Explainable intelligence</span></div></div></section><section className="login-form-side"><form className="login-form" onSubmit={submit}><div className="login-icon"><Fingerprint size={26}/></div><span className="eyebrow">YOUR SECURITY WORKSPACE</span><h2>Welcome back</h2><p>Sign in to AI-SHIELD Fusion to continue.</p><ErrorBox message={error}/><label htmlFor="identifier">Username or email</label><input id="identifier" name="identifier" autoComplete="username" placeholder="Enter your username or email" required maxLength={254}/><label htmlFor="password">Password</label><div className="password-field"><input id="password" name="password" type={show ? 'text' : 'password'} autoComplete="current-password" placeholder="Enter your password" required maxLength={128}/><button type="button" className="icon-button" aria-label={show ? 'Hide password' : 'Show password'} onClick={() => setShow(!show)}>{show ? <EyeOff size={19}/> : <Eye size={19}/>}</button></div><button className="button primary login-submit" disabled={busy}>{busy ? 'Signing in…' : 'Sign in securely'}<ArrowRight size={18}/></button><div className="login-note"><ShieldCheck size={17}/><span>Access is managed by your administrator.<br/>Contact them if you need an account.</span></div></form><div className="login-footer">Protected sessions. Role-based access. Audited activity.</div></section></div>;
}
