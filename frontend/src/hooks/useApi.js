import { useEffect, useState } from 'react';
import { api, errorMessage } from '../services/api';

export function useApi(url, revision = 0) {
  const [state, setState] = useState({data: null, loading: true, error: ''});
  useEffect(() => {
    if (!url) { setState({data: null, loading: false, error: ''}); return; }
    const controller = new AbortController();
    setState(previous => ({...previous, loading: true, error: ''}));
    api.get(url, {signal: controller.signal}).then(r => setState({data: r.data, loading: false, error: ''})).catch(error => {
      if (error.code !== 'ERR_CANCELED') setState({data: null, loading: false, error: errorMessage(error)});
    });
    return () => controller.abort();
  }, [url, revision]);
  return state;
}
