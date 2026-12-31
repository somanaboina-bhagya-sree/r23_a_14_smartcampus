import { useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import { api } from '../api';
import { useSession } from '../session';
import MapView from '../components/MapView';
import { Async, AuthImage, Field, PageHead, Pill, PriorityPill, StatusPill, useAsync, useToast } from '../components/ui';
import { CATEGORIES, COLORS, PRIORITIES, STATUSES, fmtDate, pretty, priorityColor, statusColor } from '../constants';

const pct = (x) => (x == null ? '' : ` (${Math.round(x * 100)}%)`);

function AdminPanel({ x, run }) {
  const toast = useToast();
  const [cat, setCat] = useState(x.final_category || x.ai_category || 'other');
  const [pri, setPri] = useState(x.final_priority || x.ai_priority || 'medium');
  const [staffId, setStaffId] = useState('');
  const [due, setDue] = useState('');
  const [status, setStatus] = useState(x.status);
  const [note, setNote] = useState('');
  const staff = useAsync(() => api.get('/users?role=staff'));

  return (
    <div className="card panel">
      <h3>Admin decision</h3>
      {x.needs_review && <div className="alert">Review needed: {x.review_reason || 'manual review'}</div>}
      <div className="row2">
        <Field label="Final category"><select value={cat} onChange={(e) => setCat(e.target.value)}>{CATEGORIES.map((c) => <option key={c} value={c}>{pretty(c)}</option>)}</select></Field>
        <Field label="Final priority"><select value={pri} onChange={(e) => setPri(e.target.value)}>{PRIORITIES.map((p) => <option key={p} value={p}>{pretty(p)}</option>)}</select></Field>
      </div>
      <button className="btn primary" onClick={() => run(() => api.patch(`/complaints/${x.id}/review`, { final_category: cat, final_priority: pri }), 'Decision saved')}>Confirm decision</button>

      <hr />
      <h3>Assign</h3>
      {x.final_category == null && <p className="muted small">Confirm the decision above before assigning.</p>}
      <div className="row2">
        <Field label="Staff member">
          <select value={staffId} onChange={(e) => setStaffId(e.target.value)} disabled={staff.loading}>
            <option value="">Select…</option>
            {(staff.data || []).filter((s) => s.is_active !== false).map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
          </select>
        </Field>
        <Field label="Due (optional)" hint="Defaults to the priority deadline"><input type="datetime-local" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
      </div>
      <button className="btn" disabled={!staffId || x.final_category == null}
        onClick={() => run(() => api.post(`/complaints/${x.id}/assign`, { staff_id: Number(staffId), due_at: due ? new Date(due).toISOString() : null }), 'Assigned')}>
        {x.status === 'assigned' || x.status === 'in_progress' ? 'Reassign' : 'Assign'}
      </button>

      <hr />
      <h3>Change status</h3>
      <div className="row2">
        <Field label="Status"><select value={status} onChange={(e) => setStatus(e.target.value)}>{STATUSES.map((s) => <option key={s} value={s}>{pretty(s)}</option>)}</select></Field>
        <Field label="Note (optional)"><input value={note} onChange={(e) => setNote(e.target.value)} /></Field>
      </div>
      <button className="btn" disabled={status === x.status} onClick={() => run(() => api.post(`/complaints/${x.id}/status`, { status, note: note || null }), 'Status updated')}>Update status</button>
      <p className="muted small">Admins can move a complaint to any status. Staff are limited to in progress and resolved.</p>
    </div>
  );
}

function FilePick({ label, onFile, primary }) {
  return (
    <label className={`btn ${primary ? 'primary' : ''}`}>
      {label}
      <input type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ''; if (f) onFile(f); }} />
    </label>
  );
}

function StaffPanel({ x, run }) {
  const hasEvidence = x.images.some((i) => i.kind === 'evidence');
  return (
    <div className="card panel">
      <h3>Your work</h3>
      <div className="btn-row">
        <button className="btn" disabled={x.status !== 'assigned'} onClick={() => run(() => api.post(`/complaints/${x.id}/status`, { status: 'in_progress' }), 'Marked in progress')}>Start work</button>
        <FilePick label="Upload fix photo" onFile={(f) => run(() => api.upload(`/complaints/${x.id}/evidence`, f), 'Evidence uploaded')} />
        <button className="btn primary" disabled={x.status !== 'in_progress' || !hasEvidence} onClick={() => run(() => api.post(`/complaints/${x.id}/status`, { status: 'resolved', note: 'Work completed' }), 'Marked resolved')}>Mark resolved</button>
      </div>
      {x.status === 'in_progress' && !hasEvidence && <p className="muted small">Upload a photo of the finished fix to enable “Mark resolved”.</p>}
    </div>
  );
}

function Feedback({ x, run }) {
  const [rating, setRating] = useState(0);
  const [comment, setComment] = useState('');
  return (
    <div className="card panel">
      <h3>How was the fix?</h3>
      <div className="stars">
        {[1, 2, 3, 4, 5].map((n) => (
          <button key={n} type="button" className={n <= rating ? 'on' : ''} aria-label={`${n} star${n > 1 ? 's' : ''}`} onClick={() => setRating(n)}>★</button>
        ))}
      </div>
      <Field label="Comment (optional)"><textarea rows={2} value={comment} onChange={(e) => setComment(e.target.value)} /></Field>
      <button className="btn primary" disabled={!rating} onClick={() => run(() => api.post(`/complaints/${x.id}/feedback`, { rating, comment: comment || null }), 'Thanks for your feedback')}>Submit feedback</button>
    </div>
  );
}

export default function ComplaintDetail() {
  const { id } = useParams();
  const { user } = useSession();
  const toast = useToast();
  const s = useAsync(async () => {
    const [x, history, depts] = await Promise.all([api.get(`/complaints/${id}`), api.get(`/complaints/${id}/history`), api.get('/departments').catch(() => [])]);
    return { x, history, depts };
  }, [id]);

  const run = async (fn, ok) => {
    try { await fn(); toast(ok); s.reload(); } catch (e) { toast(e.message, 'error'); }
  };

  return (
    <Async state={s}>{({ x, history, depts }) => {
      // The API only lets students/faculty open their own complaints, so these roles are always the reporter.
      const canReport = user.role === 'student' || user.role === 'faculty';
      const open = !['resolved', 'closed'].includes(x.status);
      const dept = depts.find((d) => d.id === x.department_id);
      return (
        <>
          <div className="crumbs"><Link to="/complaints">← Complaints</Link></div>
          <PageHead title={x.title} sub={`${x.code} · reported ${fmtDate(x.created_at)}`}>
            <StatusPill s={x.status} />
            <PriorityPill p={x.final_priority} />
            {x.escalated && <Pill color={COLORS.red}>Escalated</Pill>}
          </PageHead>

          <div className="grid detail">
            <div className="stack">
              <div className="card">
                <p className="prewrap">{x.description}</p>
                <dl className="facts">
                  <div><dt>Location</dt><dd>{x.location_name || '—'}</dd></div>
                  <div><dt>Department</dt><dd>{dept?.name || '—'}</dd></div>
                  <div><dt>Target date</dt><dd>{fmtDate(x.deadline)}</dd></div>
                  <div><dt>Severity / affected</dt><dd>{x.reported_severity}/5 · {x.affected_users} {x.affected_users === 1 ? 'person' : 'people'}</dd></div>
                  {x.resolved_at && <div><dt>Resolved</dt><dd>{fmtDate(x.resolved_at)}</dd></div>}
                </dl>
                {x.latitude != null && x.longitude != null && (
                  <MapView height={200} zoom={17} markers={[{ lat: x.latitude, lng: x.longitude, color: priorityColor(x.final_priority), title: x.title, lines: [x.location_name].filter(Boolean) }]} />
                )}
              </div>

              <div className="card">
                <div className="card-head"><h3>Photos</h3></div>
                {x.images.length === 0 ? <p className="muted">No photos attached.</p> : (
                  <div className="gallery">
                    {x.images.map((im) => (
                      <figure key={im.id}>
                        <AuthImage id={im.id} alt={im.kind === 'evidence' ? 'Fix evidence' : 'Complaint photo'} className="gimg" />
                        <figcaption>{im.kind === 'evidence' ? 'Fix evidence' : im.yolo_class ? `${pretty(im.yolo_class)} ${Math.round(im.yolo_confidence * 100)}%` : 'Photo'}</figcaption>
                      </figure>
                    ))}
                  </div>
                )}
                {canReport && open && <FilePick label="+ Add photo" onFile={(f) => run(() => api.upload(`/complaints/${x.id}/images`, f), 'Photo added')} />}
              </div>

              <div className="card">
                <h3>Progress</h3>
                <ol className="timeline">
                  {history.map((h, i) => (
                    <li key={i}><span className="tdot" style={{ background: statusColor(h.new_status) }} />
                      <div><b>{pretty(h.new_status)}</b><div className="muted small">{fmtDate(h.changed_at)}{h.note ? ` · ${h.note}` : ''}</div></div>
                    </li>
                  ))}
                </ol>
              </div>
            </div>

            <div className="stack">
              <div className="card">
                <h3>AI analysis</h3>
                <dl className="facts">
                  <div><dt>Suggested category</dt><dd>{pretty(x.ai_category)}{pct(x.ai_category_confidence)}</dd></div>
                  <div><dt>Suggested priority</dt><dd>{pretty(x.ai_priority)}{x.ai_priority_source ? <span className="muted"> · {x.ai_priority_source}</span> : null}</dd></div>
                  <div><dt>Final decision</dt><dd>{x.final_category ? `${pretty(x.final_category)}, ${x.final_priority}` : 'Awaiting staff review'}</dd></div>
                  {x.needs_review && <div><dt>Review reason</dt><dd>{x.review_reason || 'Manual review'}</dd></div>}
                  {x.duplicate_of_id && <div><dt>Merged with</dt><dd>{x.duplicate_of_code || `#${x.duplicate_of_id}`} (same problem, tracked once)</dd></div>}
                  {x.similar_count > 0 && <div><dt>Similar reports</dt><dd>{x.similar_count} other report{x.similar_count > 1 ? 's' : ''} merged into this one</dd></div>}
                </dl>
                <p className="muted small">AI only suggests. A person confirms the final category and priority.</p>
              </div>

              {user.role === 'admin' && <AdminPanel key={x.status + x.final_category + x.final_priority} x={x} run={run} />}
              {user.role === 'staff' && <StaffPanel x={x} run={run} />}
              {canReport && x.status === 'resolved' && <Feedback x={x} run={run} />}
              {canReport && open && (x.final_category == null || x.needs_review) && (
                <div className="card panel">
                  <h3>Wrong category?</h3>
                  <p className="muted small">Tell us the right one and staff will review it.</p>
                  <select defaultValue="" onChange={(e) => e.target.value && run(() => api.post(`/complaints/${x.id}/correct-category?category=${e.target.value}`), 'Sent for review')}>
                    <option value="">Choose the correct category…</option>
                    {CATEGORIES.map((c) => <option key={c} value={c}>{pretty(c)}</option>)}
                  </select>
                </div>
              )}
            </div>
          </div>
        </>
      );
    }}</Async>
  );
}
