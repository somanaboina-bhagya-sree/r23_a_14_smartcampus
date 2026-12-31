import { Link } from 'react-router-dom';
import { api } from '../api';
import { useSession } from '../session';
import { Async, Empty, PageHead, PriorityPill, Stat, StatusPill, useAsync, useToast, Pill } from '../components/ui';
import { COLORS, fmtDate, pretty } from '../constants';

export function ComplaintRow({ c }) {
  return (
    <Link to={`/complaints/${c.id}`} className="row-link">
      <div className="row-main">
        <div className="row-title">{c.title}</div>
        <div className="muted small">{c.code} · {c.location_name || 'No location'} · {fmtDate(c.created_at)}</div>
      </div>
      <div className="row-pills">
        <StatusPill s={c.status} />
        <PriorityPill p={c.final_priority} />
        {c.needs_review && <Pill color={COLORS.red}>Needs review</Pill>}
        {c.similar_count > 0 && <Pill color={COLORS.grey}>+{c.similar_count} similar</Pill>}
        {c.duplicate_of_code && <Pill color={COLORS.grey}>Merged with {c.duplicate_of_code}</Pill>}
      </div>
    </Link>
  );
}

function StudentHome({ user }) {
  const s = useAsync(() => api.get('/complaints?limit=50'));
  return (
    <>
      <PageHead title={`Hello, ${user.name.split(' ')[0]}`} sub="Here is what is happening with your complaints.">
        <Link className="btn primary" to="/complaints/new">+ New complaint</Link>
      </PageHead>
      <Async state={s}>{(list) => {
        const open = list.filter((x) => !['resolved', 'closed'].includes(x.status)).length;
        return (
          <>
            <div className="grid stats">
              <Stat label="Open" value={open} color={COLORS.amber} />
              <Stat label="Resolved / closed" value={list.length - open} color={COLORS.green} />
              <Stat label="Total reported" value={list.length} color={COLORS.ink} />
            </div>
            <div className="card">
              <div className="card-head"><h3>Recent complaints</h3><Link to="/complaints">View all</Link></div>
              {list.length === 0 ? <Empty>Nothing reported yet. Use “New complaint” when something needs fixing.</Empty>
                : list.slice(0, 6).map((c) => <ComplaintRow key={c.id} c={c} />)}
            </div>
          </>
        );
      }}</Async>
    </>
  );
}

export function SensorAlerts({ alerts, reload }) {
  const toast = useToast();
  const pending = alerts.filter((a) => a.status === 'pending');
  const act = async (a, action) => {
    try {
      const r = await api.post(`/iot/alerts/${a.id}/review`, { action });
      toast(action === 'confirm' ? `Complaint created (#${r.complaint_id})` : 'Alert dismissed');
      reload();
    } catch (e) { toast(e.message, 'error'); }
  };
  if (!pending.length) return null;
  return (
    <div className="card">
      <div className="card-head"><h3>Sensor alerts awaiting review ({pending.length})</h3></div>
      <p className="muted small">A complaint is only created after a person confirms the alert.</p>
      {pending.map((a) => (
        <div className="row-link static" key={a.id}>
          <div className="row-main">
            <div className="row-title">{pretty(a.sensor_type)}: {a.value} <span className="muted">(limit {a.threshold})</span></div>
            <div className="muted small">{a.location_name || a.device_id} · {fmtDate(a.created_at)}</div>
          </div>
          <div className="row-pills">
            <button className="btn small" onClick={() => act(a, 'dismiss')}>Dismiss</button>
            <button className="btn small primary" onClick={() => act(a, 'confirm')}>Confirm & create complaint</button>
          </div>
        </div>
      ))}
    </div>
  );
}

function StaffHome({ user }) {
  const s = useAsync(async () => {
    const [list, alerts] = await Promise.all([api.get('/complaints'), api.get('/iot/alerts').catch(() => [])]);
    return { list, alerts };
  });
  return (
    <>
      <PageHead title="My tasks" sub={`Complaints assigned to ${user.name}.`} />
      <Async state={s}>{({ list, alerts }) => {
        const active = list.filter((c) => !['resolved', 'closed'].includes(c.status));
        return (
          <>
            <div className="grid stats">
              <Stat label="Active tasks" value={active.length} color={COLORS.amber} />
              <Stat label="Completed" value={list.length - active.length} color={COLORS.green} />
            </div>
            <SensorAlerts alerts={alerts} reload={s.reload} />
            <div className="card">
              {list.length === 0 ? <Empty>No tasks assigned to you.</Empty> : list.map((c) => <ComplaintRow key={c.id} c={c} />)}
            </div>
          </>
        );
      }}</Async>
    </>
  );
}

function AdminHome() {
  const toast = useToast();
  const s = useAsync(async () => {
    const [sum, review, alerts] = await Promise.all([
      api.get('/analytics/summary'), api.get('/complaints?needs_review=true&limit=20'), api.get('/iot/alerts'),
    ]);
    return { sum, review, alerts };
  });
  const escalate = async () => {
    try { const r = await api.post('/admin/escalate-overdue'); toast(`${r.escalated} complaint(s) escalated`); s.reload(); }
    catch (e) { toast(e.message, 'error'); }
  };
  return (
    <>
      <PageHead title="Dashboard" sub="Overview of campus complaints.">
        <button className="btn" onClick={escalate}>Escalate overdue</button>
      </PageHead>
      <Async state={s}>{({ sum, review, alerts }) => (
        <>
          <div className="grid stats four">
            <Stat label="Total" value={sum.total} color={COLORS.ink} />
            <Stat label="Pending" value={sum.pending} color={COLORS.amber} />
            <Stat label="Resolved" value={sum.resolved} color={COLORS.green} />
            <Stat label="Avg resolution (h)" value={sum.avg_resolution_hours} color={COLORS.brand} />
          </div>
          <div className="card">
            <div className="card-head"><h3>Needs your review ({review.length})</h3><Link to="/complaints">All complaints</Link></div>
            {review.length === 0 ? <Empty>The review queue is clear.</Empty> : review.map((c) => <ComplaintRow key={c.id} c={c} />)}
          </div>
          <SensorAlerts alerts={alerts} reload={s.reload} />
        </>
      )}</Async>
    </>
  );
}

export default function Home() {
  const { user } = useSession();
  if (user.role === 'admin') return <AdminHome />;
  if (user.role === 'staff') return <StaffHome user={user} />;
  return <StudentHome user={user} />;
}
