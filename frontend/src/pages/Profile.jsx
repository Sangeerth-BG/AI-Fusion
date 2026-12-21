import { useState } from 'react';
import { useAuth } from '../context/AuthContext';
import { api, errorMessage } from '../services/api';
import { Badge, ErrorBox, KeyValues, PageTitle, Panel, date } from '../components/UI';

export default function Profile() {
  const {user, setUser} = useAuth();
  const [error, setError] = useState(''), [busy, setBusy] = useState(false);
  async function submit(event) {
    event.preventDefault(); setBusy(true); setError('');
    const values = Object.fromEntries(new FormData(event.currentTarget));
    if (values.new_password !== values.confirm_password) {setError('New passwords do not match.'); setBusy(false); return;}
    delete values.confirm_password;
    try {await api.post('/auth/change-password', values); setUser(null);} catch(e) {setError(errorMessage(e));} finally {setBusy(false);}
  }
  return <><PageTitle title="My profile" description="Your account details, access permissions and security settings."/><div className="two-column"><Panel title={user.full_name} subtitle={user.email}><Badge tone="green">{user.is_active ? 'Active account' : 'Inactive account'}</Badge><KeyValues data={{username: user.username, roles: user.roles.map(r => r.role_name).join(', '), created_at: date(user.created_at), last_login: date(user.last_login)}}/></Panel><Panel title="Change password" subtitle="Changing your password signs out all active sessions."><ErrorBox message={error}/><form className="form-stack" onSubmit={submit}><label>Current password<input type="password" name="current_password" autoComplete="current-password" required maxLength={128}/></label><label>New password<input type="password" name="new_password" autoComplete="new-password" minLength={12} maxLength={128} required/></label><label>Confirm new password<input type="password" name="confirm_password" autoComplete="new-password" minLength={12} maxLength={128} required/></label><p className="subtle">Use at least 12 characters. A longer unique passphrase is recommended.</p><button className="button primary" disabled={busy}>{busy ? 'Updating…' : 'Update password and sign out'}</button></form></Panel></div></>;
}
