import { useEffect, useState } from 'react';
import { Navigate, useNavigate } from 'react-router-dom';
import { useSession } from '../session';
import { Field } from '../components/ui';

// One login tab per kind of person. Students use a roll number; everyone else uses a Gmail / email address.
const PORTALS = {
  student: { label: 'Student', id: 'roll', canRegister: true, blurb: 'Sign in with your roll number.' },
  faculty: { label: 'Faculty', id: 'email', canRegister: true, blurb: 'Sign in with your Gmail / email address.' },
  staff: { label: 'Staff', id: 'email', canRegister: false, blurb: 'Maintenance staff sign in with the Gmail / email address given by the administrator.' },
  admin: { label: 'Admin', id: 'email', canRegister: false, blurb: 'Administrators sign in with their Gmail / email address.' },
};
// Slides = every name listed in public/campus/slides.json (written by tools/extract_video_frames.py).
// Each name needs public/campus/<name>.jpg. If the list is missing the bundled photos are used.
const DEFAULT_SLIDES = ['pace-01', 'pace-02', 'pace-03', 'pace-04', 'pace-05', 'pace-06', 'pace-07', 'pace-08', 'pace-09'];
const SLIDE_MS = 7000;

export default function Auth({ initialMode = 'login' }) {
  const { user, login, register } = useSession();
  const nav = useNavigate();
  const [portal, setPortal] = useState('student');
  const [mode, setMode] = useState(initialMode);
  const [f, setF] = useState({ name: '', roll_no: '', email: '', phone: '', password: '', confirm: '' });
  const [err, setErr] = useState('');
  const [busy, setBusy] = useState(false);
  const [slides, setSlides] = useState(DEFAULT_SLIDES);
  const [idx, setIdx] = useState(0);
  useEffect(() => {
    fetch('/campus/slides.json').then((r) => (r.ok ? r.json() : null)).then((j) => {
      const ok = Array.isArray(j) ? j.filter((n) => typeof n === 'string' && /^[\w.-]+$/.test(n)) : [];
      if (ok.length) setSlides(ok);
    }).catch(() => {});
  }, []);
  useEffect(() => {
    if (slides.length < 2 || window.matchMedia?.('(prefers-reduced-motion: reduce)').matches) return undefined;
    const t = setInterval(() => setIdx((i) => (i + 1) % slides.length), SLIDE_MS);
    return () => clearInterval(t);
  }, [slides]);
  if (user) return <Navigate to="/" replace />;

  const P = PORTALS[portal];
  const registering = mode === 'register' && P.canRegister;
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });
  const choose = (p) => { setPortal(p); setErr(''); setF({ name: '', roll_no: '', email: '', phone: '', password: '', confirm: '' }); if (!PORTALS[p].canRegister) setMode('login'); };

  const submit = async (e) => {
    e.preventDefault(); setErr('');
    if (registering && f.password !== f.confirm) return setErr('Passwords do not match');
    setBusy(true);
    try {
      if (registering) {
        await register(portal === 'student'
          ? { role: 'student', name: f.name.trim(), roll_no: f.roll_no.trim(), email: f.email.trim() || null, phone: f.phone.trim() || null, password: f.password }
          : { role: 'faculty', name: f.name.trim(), email: f.email.trim(), phone: f.phone.trim() || null, password: f.password });
      } else {
        await login(P.id === 'roll'
          ? { roll_no: f.roll_no.trim(), password: f.password, portal }
          : { email: f.email.trim(), password: f.password, portal });
      }
      nav('/');
    } catch (x) { setErr(x.message); } finally { setBusy(false); }
  };

  return (
    <div className="auth">
      <div className="auth-bg" aria-hidden="true">{slides.map((n, i) => <div key={n} className={`slide ${i === idx ? 'on' : ''}`} style={{ backgroundImage: `url(/campus/${n}.jpg)` }} />)}</div>
      <div className="auth-shade" aria-hidden="true" />

      <header className="auth-top">
        <div className="brand"><img src="/branding/pace-logo.png" alt="PACE logo" className="brand-logo" /> PACE Campus <b>AI</b><span className="brand-sub">Vallur · Ongole</span></div>
        <nav className="portal-tabs" aria-label="Choose your login">
          {Object.entries(PORTALS).map(([key, p]) => (
            <button key={key} type="button" className={`portal-tab ${portal === key ? 'on' : ''}`} aria-pressed={portal === key} onClick={() => choose(key)}>
              {p.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="auth-center">
        <form className="auth-card" onSubmit={submit} noValidate={false}>
          <div className="auth-badge">{P.label} {registering ? 'registration' : 'login'}</div>
          <h1>{registering ? 'Create your account' : 'Welcome back'}</h1>
          <p className="muted">{registering ? (portal === 'student' ? 'Register with your roll number to report and track campus issues.' : 'Register with your Gmail / email address.') : P.blurb}</p>

          {P.canRegister && (
            <div className="seg" role="tablist">
              <button type="button" className={!registering ? 'on' : ''} onClick={() => { setMode('login'); setErr(''); }}>Login</button>
              <button type="button" className={registering ? 'on' : ''} onClick={() => { setMode('register'); setErr(''); }}>Register</button>
            </div>
          )}

          {err && <div className="alert error" role="alert">{err}</div>}

          {registering && <Field label="Full name"><input required minLength={2} autoComplete="name" value={f.name} onChange={set('name')} /></Field>}

          {P.id === 'roll'
            ? <Field label="Roll number"><input required className="upper" autoFocus autoComplete="username" placeholder="e.g. 21CS001" minLength={3} maxLength={30} value={f.roll_no} onChange={set('roll_no')} /></Field>
            : <Field label="Gmail / email"><input required type="email" autoFocus autoComplete="username" placeholder="yourname@gmail.com" value={f.email} onChange={set('email')} /></Field>}

          {registering && portal === 'student' && (
            <div className="row2">
              <Field label="Gmail / email" hint="Optional"><input type="email" autoComplete="email" value={f.email} onChange={set('email')} /></Field>
              <Field label="Phone" hint="Optional"><input type="tel" autoComplete="tel" value={f.phone} onChange={set('phone')} /></Field>
            </div>
          )}
          {registering && portal === 'faculty' && <Field label="Phone" hint="Optional"><input type="tel" autoComplete="tel" value={f.phone} onChange={set('phone')} /></Field>}

          <Field label="Password" hint={registering ? 'At least 8 characters' : undefined}>
            <input required type="password" minLength={registering ? 8 : undefined} maxLength={72} autoComplete={registering ? 'new-password' : 'current-password'} value={f.password} onChange={set('password')} />
          </Field>
          {registering && <Field label="Confirm password"><input required type="password" autoComplete="new-password" value={f.confirm} onChange={set('confirm')} /></Field>}

          <button className="btn primary block" disabled={busy}>{busy ? 'Please wait…' : registering ? 'Create account' : `Sign in as ${P.label.toLowerCase()}`}</button>
          {!P.canRegister && <p className="auth-note">{P.label} accounts are created by an administrator. There is no public sign-up.</p>}
        </form>
      </main>

      <footer className="auth-foot">Report it. Track it. Get it fixed.</footer>
    </div>
  );
}
