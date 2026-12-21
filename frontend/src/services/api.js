import axios from 'axios';

export const api = axios.create({baseURL: import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000/api/v1', withCredentials: true, timeout: 120000});
api.interceptors.request.use(config => {
  const cookie = document.cookie.split('; ').find(value => value.startsWith('fusion_csrf='));
  if (cookie) config.headers['X-CSRF-Token'] = decodeURIComponent(cookie.split('=')[1]);
  return config;
});
api.interceptors.response.use(response => response, error => {
  if (error.response?.status === 401 && !error.config?.url?.endsWith('/auth/login')) {
    window.dispatchEvent(new Event('fusion-session-expired'));
  }
  return Promise.reject(error);
});
export function errorMessage(error) {
  if (error.response?.data?.error) {
    const value = error.response.data.error;
    return value.details?.length ? `${value.message}: ${value.details.map(e => `${e.location.join('.')} ${e.message}`).join('; ')}` : value.message;
  }
  return error.response?.data?.detail || 'Cannot reach the API. Check the backend service and your connection.';
}
