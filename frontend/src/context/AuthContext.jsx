import { createContext, useContext, useEffect, useState } from 'react';
import { api } from '../services/api';

const AuthContext = createContext(null);
export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  useEffect(() => {const expired = () => setUser(null); window.addEventListener('fusion-session-expired', expired); return () => window.removeEventListener('fusion-session-expired', expired);}, []);
  useEffect(() => { let alive = true; api.get('/auth/me').then(r => {if (alive) setUser(r.data);}).catch(() => {}).finally(() => {if (alive) setLoading(false);}); return () => {alive = false;}; }, []);
  async function login(values) { const {data} = await api.post('/auth/login', values); setUser(data); }
  async function logout() { await api.post('/auth/logout'); setUser(null); }
  return <AuthContext.Provider value={{user, loading, login, logout, setUser, can: permission => !!user?.permissions?.includes(permission)}}>{children}</AuthContext.Provider>;
}
export const useAuth = () => useContext(AuthContext);
