import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';

const mocks = vi.hoisted(() => ({get: vi.fn(), post: vi.fn(), user: null, loading: false, login: vi.fn(), can: vi.fn(() => true)}));
vi.mock('../services/api', () => ({api: {get: mocks.get, post: mocks.post}, errorMessage: e => e.message || 'API error'}));
vi.mock('../context/AuthContext', () => ({useAuth: () => ({user: mocks.user, loading: mocks.loading, login: mocks.login, can: mocks.can})}));
import Login from '../pages/Login';
import Dashboard from '../pages/Dashboard';
import Network from '../pages/Network';
import Alerts from '../pages/Alerts';
import { ProtectedRoute } from '../App';

function show(component) {return render(<MemoryRouter>{component}</MemoryRouter>);}
const schema = [{name: 'flow_duration', type: 'number', required: true}, {name: 'protocol', type: 'categorical', categories: ['tcp', 'udp'], required: true}];
const model = {model_id: 'm1', dataset_name: 'cicids2017', algorithm: 'random_forest', classification_type: 'binary', model_version: 'test', feature_schema: schema, class_labels: ['Normal', 'Malicious'], is_active: true, training_parameters: {}};
const prediction = {prediction_id: 'p1', predicted_label: 'Normal', confidence_score: .7, risk_score: 0, inference_time_ms: 1.2, explanation: {status: 'unavailable', text: 'Unsupported model fixture'}, risk_assessment: {severity: 'Low', reason: 'Normal category'}, event: {is_simulated: false}};
beforeEach(() => {vi.clearAllMocks(); mocks.user = null; mocks.loading = false; mocks.can.mockReturnValue(true); mocks.login.mockResolvedValue(); mocks.get.mockImplementation(async url => ({data: url.startsWith('/models') ? [model] : {items: [], total: 0, page_size: 20}})); mocks.post.mockResolvedValue({data: prediction});});

describe('Authentication', () => {
  it('submits login credentials and toggles password visibility', async () => {
    show(<Login/>); const user = userEvent.setup();
    await user.type(screen.getByLabelText('Username or email'), 'analyst');
    await user.type(screen.getByLabelText('Password', {exact: true}), 'passphrase');
    await user.click(screen.getByLabelText('Show password'));
    expect(screen.getByLabelText('Password', {exact: true})).toHaveAttribute('type', 'text');
    await user.click(screen.getByRole('button', {name: /sign in securely/i}));
    expect(mocks.login).toHaveBeenCalledWith({identifier: 'analyst', password: 'passphrase'});
  });
  it('renders a failed login error', async () => {
    mocks.login.mockRejectedValue(new Error('Invalid credentials')); show(<Login/>);
    const user = userEvent.setup(); await user.type(screen.getByLabelText('Username or email'), 'bad'); await user.type(screen.getByLabelText('Password', {exact: true}), 'bad'); await user.click(screen.getByRole('button', {name: /sign in securely/i}));
    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid credentials');
  });
  it('redirects unauthenticated protected routes', () => {
    show(<Routes><Route element={<ProtectedRoute/>}><Route path="/" element={<div>Secret dashboard</div>}/></Route><Route path="/login" element={<div>Login required</div>}/></Routes>);
    expect(screen.getByText('Login required')).toBeInTheDocument(); expect(screen.queryByText('Secret dashboard')).not.toBeInTheDocument();
  });
  it('displays loading while the session is checked', () => {mocks.loading = true; show(<ProtectedRoute/>); expect(screen.getByRole('status')).toHaveTextContent('Loading');});
  it('denies a route without the permission', () => {mocks.user = {username: 'viewer'}; mocks.can.mockReturnValue(false); show(<ProtectedRoute permission="users:manage"/>); expect(screen.getByText('Access restricted')).toBeInTheDocument();});
});

describe('Stored dashboard data', () => {
  it('renders values returned by the backend and honest empty charts', async () => {
    mocks.get.mockImplementation(async url => ({data: url.endsWith('/summary') ? {total_events: 1234, normal_events: 900, malicious_events: 334, active_alerts: 23, critical_alerts: 2, high_alerts: 4, registered_models: 0, simulated_events: 0, models: [], latest_events: []} : []}));
    show(<Dashboard/>); expect(await screen.findByText('1,234')).toBeInTheDocument(); expect(await screen.findByText('No network activity')).toBeInTheDocument();
  });
  it('shows backend errors', async () => {mocks.get.mockRejectedValue(new Error('Database unavailable')); show(<Dashboard/>); await waitFor(() => expect(screen.getAllByRole('alert').length).toBeGreaterThan(0));});
});

describe('Prediction inputs', () => {
  it('generates model fields and submits a single prediction', async () => {
    show(<Network/>); const user = userEvent.setup(); await screen.findByRole('option', {name: /random_forest/});
    await user.selectOptions(screen.getByLabelText('Trained model'), 'm1'); await user.click(screen.getByRole('button', {name: 'Manual input'}));
    await user.type(screen.getByLabelText('flow duration'), '5'); await user.selectOptions(screen.getByLabelText('protocol'), 'tcp');
    await user.click(screen.getByRole('button', {name: /run intrusion analysis/i}));
    expect(mocks.post).toHaveBeenCalledWith('/network/predict', {model_id: 'm1', dataset_name: 'cicids2017', features: {flow_duration: 5, protocol: 'tcp'}});
    expect(await screen.findByText('70.00%')).toBeInTheDocument(); expect(screen.getByText('Analysis results')).toBeInTheDocument();
  });
  it('uploads CSV evidence with the selected model', async () => {
    mocks.post.mockResolvedValue({data: {items: [prediction], total: 1}}); show(<Network/>); const user = userEvent.setup();
    await screen.findByRole('option', {name: /random_forest/}); await user.selectOptions(screen.getByLabelText('Trained model'), 'm1');
    await user.upload(screen.getByLabelText('Network CSV file'), new File(['flow_duration,protocol\n2,tcp'], 'flow.csv', {type: 'text/csv'}));
    expect(screen.getByLabelText('Network CSV file').files).toHaveLength(1);
    // jsdom 26 reports valueMissing for user-event's populated FileList; test the submit handler directly.
    fireEvent.submit(screen.getByLabelText('Network CSV file').closest('form'));
    await waitFor(() => expect(mocks.post).toHaveBeenCalled()); const [url, body] = mocks.post.mock.calls[0];
    expect(url).toBe('/network/predict-batch'); expect(body.get('model_id')).toBe('m1'); expect(body.get('file').name).toBe('flow.csv');
  });
  it('shows model unavailable instead of a prediction fallback', async () => {
    mocks.get.mockResolvedValue({data: []}); show(<Network/>); expect(await screen.findByText('Model unavailable')).toBeInTheDocument(); expect(screen.queryByText('Run intrusion analysis')).not.toBeInTheDocument();
  });
  it('keeps prediction controls unavailable to viewers', async () => {mocks.can.mockReturnValue(false); show(<Network/>); expect(await screen.findByText('Read-only access')).toBeInTheDocument();});
});

it('filters alerts by status and severity through API parameters', async () => {
  show(<Alerts/>); const user = userEvent.setup(); await user.selectOptions(screen.getByLabelText('Filter by status'), 'Investigating'); await user.selectOptions(screen.getByLabelText('Filter by severity'), 'Critical');
  await waitFor(() => expect(mocks.get).toHaveBeenCalledWith(expect.stringContaining('status=Investigating&severity=Critical'), expect.anything()));
});
