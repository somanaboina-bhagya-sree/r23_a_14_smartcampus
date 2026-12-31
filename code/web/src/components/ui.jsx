import { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { priorityColor, statusColor, pretty } from '../constants';

export const Pill = ({ color = '#5F7285', children }) => (
  <span className="pill" style={{ '--c': color }}>{children}</span>
);
export const StatusPill = ({ s }) => <Pill color={statusColor(s)}>{pretty(s)}</Pill>;
export const PriorityPill = ({ p }) => (p ? <Pill color={priorityColor(p)}>{pretty(p)}</Pill> : null);

export const Spinner = () => <div className="spinner" role="status" aria-label="Loading" />;

export const Empty = ({ children }) => <div className="empty">{children}</div>;

export const PageHead = ({ title, sub, children }) => (
  <div className="page-head">
    <div><h1>{title}</h1>{sub && <p className="muted">{sub}</p>}</div>
    <div className="page-actions">{children}</div>
  </div>
);

/** Run an async loader, track loading/error, expose reload(). */
export function useAsync(fn, deps = []) {
  const [state, setState] = useState({ data: null, error: null, loading: true });
  const seq = useRef(0);
  const run = useCallback(() => {
    const id = ++seq.current;
    setState((s) => ({ ...s, loading: true, error: null }));
    fn().then(
      (data) => id === seq.current && setState({ data, error: null, loading: false }),
      (error) => id === seq.current && setState({ data: null, error, loading: false }),
    );
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);
  useEffect(() => { run(); }, [run]);
  return { ...state, reload: run };
}

/** Renders loading / error states, then calls children(data). */
export function Async({ state, children }) {
  if (state.loading && !state.data) return <div className="center"><Spinner /></div>;
  if (state.error) {
    return (
      <div className="alert error">
        {state.error.message}
        <button className="btn small" onClick={state.reload}>Retry</button>
      </div>
    );
  }
  return children(state.data);
}

const ToastCtx = createContext(() => {});
export const useToast = () => useContext(ToastCtx);

export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((message, kind = 'ok') => {
    const id = Math.random().toString(36).slice(2);
    setItems((l) => [...l, { id, message, kind }]);
    setTimeout(() => setItems((l) => l.filter((x) => x.id !== id)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" aria-live="polite">
        {items.map((t) => <div key={t.id} className={`toast ${t.kind}`}>{t.message}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}

/** Image that needs the auth header, so it is fetched as a blob. */
export function AuthImage({ id, alt, className }) {
  const [src, setSrc] = useState(null);
  const [failed, setFailed] = useState(false);
  useEffect(() => {
    let url; let alive = true;
    api.blob(`/images/${id}`).then((b) => { if (alive) { url = URL.createObjectURL(b); setSrc(url); } }).catch(() => alive && setFailed(true));
    return () => { alive = false; if (url) URL.revokeObjectURL(url); };
  }, [id]);
  if (failed) return <div className={`img-fallback ${className || ''}`}>Image unavailable</div>;
  if (!src) return <div className={`img-fallback ${className || ''}`}><Spinner /></div>;
  return (
    <a href={src} target="_blank" rel="noreferrer" title="Open full size">
      <img src={src} alt={alt} className={className} />
    </a>
  );
}

export const Field = ({ label, hint, children }) => (
  <label className="field">
    <span className="field-label">{label}</span>
    {children}
    {hint && <span className="hint">{hint}</span>}
  </label>
);

export const Chips = ({ options, value, onChange, label = (o) => o }) => (
  <div className="chips">
    {options.map((o) => (
      <button key={String(o)} type="button" className={`chip ${value === o ? 'on' : ''}`} onClick={() => onChange(o)}>
        {label(o)}
      </button>
    ))}
  </div>
);

/** Stat counter with glow effect and animated count-up. */
export const Stat = ({ label, value, color }) => (
  <div className="card stat glow" style={{ '--c': color || 'var(--brand)' }}>
    <CountUp value={value} color={color} />
    <div className="muted">{label}</div>
  </div>
);

/** Animates a number from 0 (or the previous value) to the target over ~700 ms. */
export function CountUp({ value, color }) {
  const [shown, setShown] = useState(0);
  const prev = useRef(0);
  useEffect(() => {
    const target = Number.isFinite(value) ? value : 0;
    const from = prev.current || 0;
    prev.current = target;
    if (from === target) { setShown(target); return undefined; }
    const t0 = performance.now();
    const dur = 700;
    let raf;
    const tick = (t) => {
      const k = Math.min(1, (t - t0) / dur);
      const eased = 1 - (1 - k) ** 3; // ease-out cubic
      setShown(Math.round(from + (target - from) * eased));
      if (k < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [value]);
  const isFloat = Number.isFinite(value) && !Number.isInteger(value);
  return <div className="stat-value" style={{ color }}>{isFloat ? (shown + (value - Math.round(value))).toFixed(2) : shown ?? '—'}</div>;
}
