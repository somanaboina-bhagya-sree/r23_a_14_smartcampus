import { useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import MapView from '../components/MapView';
import { Field, PageHead, useToast } from '../components/ui';
import { CATEGORIES, pretty } from '../constants';

const SpeechRec = typeof window !== 'undefined' ? window.SpeechRecognition || window.webkitSpeechRecognition : null;
const MAX_PHOTOS = 4;

export default function NewComplaint() {
  const toast = useToast();
  const [f, setF] = useState({ title: '', description: '', location_name: '', category: '', reported_severity: 2, affected_users: 1 });
  const [point, setPoint] = useState(null);
  const [photos, setPhotos] = useState([]);
  const [vision, setVision] = useState(null); // { busy } | { data } | { error }
  const [hint, setHint] = useState(null);
  const [hinting, setHinting] = useState(false);
  const [busy, setBusy] = useState(false);
  const [done, setDone] = useState(null);
  const [listening, setListening] = useState(false);
  const rec = useRef(null);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const photosRef = useRef([]);
  photosRef.current = photos;
  useEffect(() => () => { photosRef.current.forEach((p) => URL.revokeObjectURL(p.url)); }, []); // free previews on unmount

  const suggest = async () => {
    if (f.description.trim().length < 10) return toast('Describe the problem first (at least 10 characters)', 'error');
    setHinting(true);
    try {
      setHint(await api.post('/complaints/predict', {
        description: `${f.title}. ${f.description}`, location_name: f.location_name,
        reported_severity: Number(f.reported_severity), affected_users: Number(f.affected_users) || 1,
      }));
    } catch (e) { toast(e.message, 'error'); } finally { setHinting(false); }
  };

  const gps = () => {
    if (!navigator.geolocation) return toast('Location is not available in this browser. Click the map instead.', 'error');
    navigator.geolocation.getCurrentPosition(
      (p) => setPoint({ lat: p.coords.latitude, lng: p.coords.longitude }),
      () => toast('Could not get your location. Click the map to pin it instead.', 'error'),
      { enableHighAccuracy: true, timeout: 10000 },
    );
  };

  const voice = () => {
    if (listening) { rec.current?.stop(); return; }
    const r = new SpeechRec();
    r.lang = navigator.language || 'en-IN'; r.interimResults = true; r.continuous = false;
    const base = f.description ? f.description.trimEnd() + ' ' : '';
    r.onresult = (e) => setF((x) => ({ ...x, description: base + Array.from(e.results).map((m) => m[0].transcript).join('') }));
    r.onend = () => setListening(false);
    r.onerror = () => { setListening(false); toast('Voice input failed. Check microphone permission.', 'error'); };
    rec.current = r; setListening(true); r.start();
  };

  // Ask the AI what the photo shows and which kind of complaint it is (suggestion only).
  const analyzePhoto = async (file) => {
    setVision({ busy: true });
    try {
      const d = await api.upload('/complaints/analyze-photo', file);
      setVision({ data: d });
      if (d.category) setF((x) => (x.category ? x : { ...x, category: d.category })); // only fills an empty choice
    } catch (x) { setVision({ error: x.message }); }
  };
  const useAiText = () => setF((x) => ({ ...x, title: x.title || vision.data.title, description: x.description || vision.data.description }));

  const addPhotos = (e) => {
    const files = Array.from(e.target.files || []);
    e.target.value = '';
    const ok = files.filter((x) => ['image/jpeg', 'image/png', 'image/webp'].includes(x.type) && x.size <= 8 * 1024 * 1024);
    if (ok.length < files.length) toast('Only JPEG, PNG or WebP images up to 8 MB are accepted', 'error');
    setPhotos((l) => [...l, ...ok.map((file) => ({ file, url: URL.createObjectURL(file) }))].slice(0, MAX_PHOTOS));
    if (ok.length && !vision?.data && !vision?.busy) analyzePhoto(ok[0]);
  };
  const removePhoto = (i) => { setPhotos((l) => { URL.revokeObjectURL(l[i].url); return l.filter((_, j) => j !== i); }); if (photos.length <= 1) setVision(null); };

  const submit = async (e) => {
    e.preventDefault(); setBusy(true);
    try {
      const r = await api.post('/complaints', {
        title: f.title.trim(), description: f.description.trim(), location_name: f.location_name.trim(),
        latitude: point?.lat ?? null, longitude: point?.lng ?? null,
        reported_severity: Number(f.reported_severity), affected_users: Number(f.affected_users) || 1,
        category: f.category || null,
      });
      const detections = []; const failed = [];
      for (const p of (r.already_submitted ? [] : photos)) {
        try {
          const u = await api.upload(`/complaints/${r.complaint.id}/images`, p.file);
          if (u.detection) detections.push(`${pretty(u.detection.cls)} (${Math.round(u.detection.conf * 100)}%)`);
        } catch (x) { failed.push(x.message); }
      }
      setDone({ ...r, detections, failed });
    } catch (x) { toast(x.message, 'error'); } finally { setBusy(false); }
  };

  if (done) {
    const c = done.complaint;
    return (
      <div className="card success">
        <div className="tick">✓</div>
        <h1>{c.code}</h1>
        <p>{done.message} We will notify you as it progresses.</p>
        {done.already_submitted && <div className="alert">You had already sent this complaint, so no second copy was created.</div>}
        {done.possible_duplicate && <div className="alert">The same problem was already reported. Your report is linked to the original, so it is tracked once and you will still get every update.</div>}
        {done.detections.length > 0 && <div className="alert">Photo check: {done.detections.join(', ')}</div>}
        {done.failed.length > 0 && <div className="alert error">Some photos could not be uploaded: {done.failed.join('; ')}. You can add them from the complaint page.</div>}
        <div className="btn-row">
          <Link className="btn primary" to={`/complaints/${c.id}`}>View complaint</Link>
          <button className="btn" onClick={() => { setDone(null); setF({ title: '', description: '', location_name: '', category: '', reported_severity: 2, affected_users: 1 }); setPhotos([]); setPoint(null); setHint(null); setVision(null); }}>Report another</button>
        </div>
      </div>
    );
  }

  return (
    <>
      <PageHead title="New complaint" sub="Tell us what needs fixing. AI suggests a category and priority, and staff confirm the final decision." />
      <form className="grid two" onSubmit={submit}>
        <div className="card">
          <Field label="Short title"><input required minLength={3} maxLength={200} value={f.title} onChange={set('title')} placeholder="e.g. Socket sparking in Hostel A" /></Field>
          <Field label="What is the problem?">
            <div className="with-btn">
              <textarea required minLength={10} maxLength={4000} rows={6} value={f.description} onChange={set('description')} onBlur={() => f.description.trim().length >= 10 && !hint && suggest()} />
              {SpeechRec && <button type="button" className={`btn small ${listening ? 'danger' : ''}`} onClick={voice}>{listening ? '● Stop' : '🎤 Speak'}</button>}
            </div>
          </Field>
          <div className="btn-row">
            <button type="button" className="btn small" onClick={suggest} disabled={hinting}>{hinting ? 'Analysing…' : '✨ Suggest category & priority'}</button>
          </div>
          <details className="ai-examples">
            <summary className="muted small">What can the AI suggest? See examples</summary>
            <ul className="ai-example-list">
              <li><b>Car parking</b> — “Cars parked in front of the main block are blocking the walkway near the gate”</li>
              <li><b>Cleaning</b> — “Classroom 204 has not been cleaned for three days, dust everywhere”</li>
              <li><b>Electrical</b> — “Fan in lab 3 is sparking and the switch board smells burnt”</li>
              <li><b>Water supply</b> — “Water pipe leaking near the hostel washroom, water spreading on the floor”</li>
              <li><b>Wi-Fi</b> — “Wi-Fi keeps disconnecting in the library, cannot attend online classes”</li>
            </ul>
          </details>
          {hint && (
            <div className="alert info">
              <div>
                {hint.category == null
                  ? 'The AI model is not available. Choose a category below; staff will review.'
                  : <>AI suggests <b>{pretty(hint.category)}</b> ({Math.round(hint.confidence * 100)}% sure), priority <b>{hint.priority ?? 'to be decided'}</b>.</>}
              </div>
              {hint.safety && <div><b>Possible safety issue.</b> This will be reviewed by staff urgently. If anyone is in danger, contact campus security now.</div>}
              <div className="muted small">This is only a suggestion. Staff confirm the final decision.</div>
            </div>
          )}
          <div className="row2">
            <Field label="Category (optional)">
              <select value={f.category} onChange={set('category')}><option value="">Let AI decide</option>{CATEGORIES.map((c) => <option key={c} value={c}>{pretty(c)}</option>)}</select>
            </Field>
            <Field label="Location (building, room)"><input maxLength={200} value={f.location_name} onChange={set('location_name')} /></Field>
          </div>
          <div className="row2">
            <Field label={`How serious? (${f.reported_severity}/5)`}>
              <input type="range" min="1" max="5" value={f.reported_severity} onChange={set('reported_severity')} />
            </Field>
            <Field label="People affected"><input type="number" min="1" max="100000" value={f.affected_users} onChange={set('affected_users')} /></Field>
          </div>
        </div>

        <div className="card">
          <div className="card-head"><h3>Pin the location</h3><button type="button" className="btn small" onClick={gps}>Use my location</button></div>
          <MapView height={280} pitch={0} pin={point} onPick={(lat, lng) => setPoint({ lat, lng })} />
          <p className="muted small">{point ? `Pinned ${point.lat.toFixed(5)}, ${point.lng.toFixed(5)}` : 'Click the map to pin the exact spot (optional). Use “3D view” to see the buildings.'}</p>

          <div className="card-head"><h3>Photos</h3><span className="muted small">{photos.length}/{MAX_PHOTOS}</span></div>
          <div className="thumbs">
            {photos.map((p, i) => (
              <div className="thumb" key={p.url}><img src={p.url} alt={`Attachment ${i + 1}`} /><button type="button" aria-label="Remove photo" onClick={() => removePhoto(i)}>×</button></div>
            ))}
            {photos.length < MAX_PHOTOS && (
              <label className="thumb add">+<input type="file" accept="image/jpeg,image/png,image/webp" multiple onChange={addPhotos} hidden /></label>
            )}
          </div>
          {vision?.busy && <div className="alert info">🔍 AI is looking at your photo…</div>}
          {vision?.error && <div className="alert error">Photo check failed: {vision.error}</div>}
          {vision?.data && (
            <div className="alert info">
              {vision.data.category ? (
                <>
                  <div>📷 <b>{vision.data.label || 'Photo checked'}</b> — AI suggests <b>{pretty(vision.data.category)}</b>{vision.data.confidence != null && <> ({Math.round(vision.data.confidence * 100)}% sure)</>}.</div>
                  {vision.data.description && <div className="muted small">{vision.data.description}</div>}
                  {vision.data.safety && <div><b>Possible safety issue.</b> If anyone is in danger, contact campus security now.</div>}
                  <div className="btn-row">
                    {f.category !== vision.data.category && <button type="button" className="btn small" onClick={() => setF((x) => ({ ...x, category: vision.data.category }))}>Use {pretty(vision.data.category)}</button>}
                    {(vision.data.title || vision.data.description) && <button type="button" className="btn small" onClick={useAiText}>Fill empty title / description</button>}
                  </div>
                </>
              ) : <div>{vision.data.note}</div>}
              <div className="muted small">Only a suggestion. Staff confirm the final category.</div>
            </div>
          )}
          <button className="btn primary block" disabled={busy}>{busy ? 'Submitting…' : 'Submit complaint'}</button>
        </div>
      </form>
    </>
  );
}
