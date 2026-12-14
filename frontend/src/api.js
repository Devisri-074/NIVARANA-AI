const API_BASE = '/api';
const TOKEN_KEY = 'nivarana_jwt_token';

let onUnauthorizedHandler = null;

export function setUnauthorizedHandler(fn) {
  onUnauthorizedHandler = fn;
}

export function getAuthToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setAuthToken(token) {
  if (token) {
    localStorage.setItem(TOKEN_KEY, token);
  } else {
    localStorage.removeItem(TOKEN_KEY);
  }
}

async function request(path, options = {}) {
  const token = getAuthToken();
  const headers = { ...(options.headers || {}) };
  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const res = await fetch(`${API_BASE}${path}`, { ...options, headers });
  if (res.status === 401 && onUnauthorizedHandler && !path.startsWith('/auth/login')) {
    onUnauthorizedHandler();
  }
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      detail = body.detail || detail;
    } catch {
      // ignore json error
    }
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  login: (email, password) =>
    request('/auth/login', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ email, password }),
    }),
  me: () => request('/auth/me'),
  logout: () => request('/auth/logout', { method: 'POST' }),

  getPlants: () => request('/plants'),
  getOverview: (plantId = 'PLANT-NORTH') => request(`/overview?plant_id=${encodeURIComponent(plantId)}`),
  getMachines: (plantId = 'PLANT-NORTH') => request(`/machines?plant_id=${encodeURIComponent(plantId)}`),
  getAlerts: (plantId = 'PLANT-NORTH') => request(`/alerts?plant_id=${encodeURIComponent(plantId)}`),
  getOperations: (plantId = 'PLANT-NORTH') => request(`/operations?plant_id=${encodeURIComponent(plantId)}`),

  actOnAlert: (alertId, payload) =>
    request(`/alerts/${alertId}/action`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  decideRecommendation: (recId, payload) =>
    request(`/recommendations/${recId}/decision`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  simulateAnomaly: (payload) =>
    request('/simulate/anomaly', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  resetDemo: () => request('/reset', { method: 'POST' }),

  uploadCsv: (datasetType, plantId, file) => {
    const formData = new FormData();
    formData.append('dataset_type', datasetType);
    formData.append('plant_id', plantId);
    formData.append('file', file);
    return request('/ingest/upload', {
      method: 'POST',
      body: formData,
    });
  },

  askAssistant: (question, plantId = 'PLANT-NORTH') =>
    request('/assistant', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ question, plant_id: plantId }),
    }),

  simulateWhatIf: (payload) =>
    request('/simulate/whatif', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getNlpInsights: (plantId = 'PLANT-NORTH') =>
    request(`/insights/nlp?plant_id=${encodeURIComponent(plantId)}`),

  getHandoverBrief: (plantId = 'PLANT-NORTH') =>
    request(`/handover-brief?plant_id=${encodeURIComponent(plantId)}`),

  getModelHealth: (plantId = 'PLANT-NORTH') =>
    request(`/model/health?plant_id=${encodeURIComponent(plantId)}`),

  retrainModels: () => request('/model/retrain', { method: 'POST' }),
};
