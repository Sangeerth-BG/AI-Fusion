import { Navigate, Outlet, Route, Routes } from 'react-router-dom';
import { Component } from 'react';
import { useAuth } from './context/AuthContext';
import { Empty, Loading } from './components/UI';
import AppLayout from './layouts/AppLayout';
import Login from './pages/Login';
import Dashboard from './pages/Dashboard';
import Behaviour from './pages/Behaviour';
import Network from './pages/Network';
import Alerts from './pages/Alerts';
import Models from './pages/Models';
import Events from './pages/Events';
import Profile from './pages/Profile';
import Admin from './pages/Admin';

export function ProtectedRoute({permission}) {
  const {user, loading, can} = useAuth();
  if (loading) return <Loading/>;
  if (!user) return <Navigate to="/login" replace/>;
  if (permission && !can(permission)) return <Empty title="Access restricted" text="Your assigned role does not permit this page."/>;
  return <Outlet/>;
}
class ErrorBoundary extends Component {
  state = {error: false};
  static getDerivedStateFromError() {return {error: true};}
  render() {return this.state.error ? <div className="state"><h1>Unable to display this page</h1><p>Reload the application. Stored server records are unaffected.</p><button className="button primary" onClick={() => location.reload()}>Reload</button></div> : this.props.children;}
}
export default function App() {
  return <ErrorBoundary><Routes><Route path="/login" element={<Login/>}/><Route element={<ProtectedRoute/>}><Route element={<AppLayout/>}><Route element={<ProtectedRoute permission="dashboard:read"/>}><Route index element={<Dashboard/>}/></Route><Route element={<ProtectedRoute permission="network:read"/>}><Route path="uba" element={<Behaviour/>}/><Route path="network" element={<Network/>}/><Route path="events" element={<Events/>}/></Route><Route element={<ProtectedRoute permission="alerts:read"/>}><Route path="alerts" element={<Alerts/>}/></Route><Route element={<ProtectedRoute permission="models:read"/>}><Route path="models" element={<Models/>}/></Route><Route path="profile" element={<Profile/>}/><Route element={<ProtectedRoute permission="users:manage"/>}><Route path="admin" element={<Admin/>}/></Route><Route path="*" element={<Empty title="Page not found" text="Choose a page from the operations menu."/>}/></Route></Route></Routes></ErrorBoundary>;
}
