// Thin fetch wrapper for the PACE Campus AI API. Token lives in localStorage so a refresh keeps you signed in.
const BASE = import.meta.env.VITE_API_URL || '/api/v1';
const KEY = 'sc_token';

// Exposed so components can build authenticated asset URLs (e.g. profile photos).
export const baseUrl = BASE;

let token = localStorage.getItem(KEY);
let onUnauthorized = () => {};

export const setToken = (t) => {
  token = t;
  t ? localStorage.setItem(KEY, t) : localStorage.removeItem(KEY);
};
export const getToken = () => token;
export const setUnauthorizedHandler = (fn) => { onUnauthorized = fn; };

export class ApiError extends Error {
  constructor(message, status) { super(message); this.status = status; }
}

function errorText(body, status) {
  const d = body && body.detail;
  if (typeof d === 'string') return d;
  if (Array.isArray(d)) {
    return d.map((e) => {
      const msg = String(e.msg || '').replace(/^Value error, /, '');
      const field = (e.loc || []).slice(1).join('.');
      return field ? `${field}: ${msg}` : msg;
    }).join('; ');
  }
  return `Request failed (${status})`;
}

async function request(method, path, body, { form = false, raw = false } = {}) {
  const headers = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body !== undefined && !form) headers['Content-Type'] = 'application/json';
  let res;
  try {
    res = await fetch(BASE + path, { method, headers, body: body === undefined ? undefined : form ? body : JSON.stringify(body) });
  } catch {
    throw new ApiError('Cannot reach the server. Is the backend running?', 0);
  }
  if (res.status === 401 && token && !path.startsWith('/auth/login')) onUnauthorized();
  if (!res.ok) {
    let data = null;
    try { data = await res.json(); } catch { /* not json */ }
    throw new ApiError(errorText(data, res.status), res.status);
  }
  if (raw) return res;
  return res.status === 204 ? null : res.json();
}

export const api = {
  get: (p) => request('GET', p),
  post: (p, b) => request('POST', p, b ?? {}),
  patch: (p, b) => request('PATCH', p, b ?? {}),
  put: (p, b) => request('PUT', p, b ?? {}),
  delete: (p) => request('DELETE', p),
  upload: (p, file) => {
    const fd = new FormData();
    fd.append('file', file);
    return request('POST', p, fd, { form: true });
  },
  // Protected images need the Authorization header, so we fetch them as blobs.
  blob: async (p) => (await request('GET', p, undefined, { raw: true })).blob(),
};
