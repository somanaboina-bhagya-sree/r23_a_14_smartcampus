import { useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import { api } from '../api';
import { useSession } from '../session';
import { Async, Chips, Empty, PageHead, PriorityPill, StatusPill, useAsync, Pill } from '../components/ui';
import { COLORS, STATUSES, fmtDate, pretty } from '../constants';

export default function ComplaintList() {
  const { user } = useSession();
  const admin = user.role === 'admin';
  const [status, setStatus] = useState('');
  const [review, setReview] = useState(false);
  const [dept, setDept] = useState('');
  const [q, setQ] = useState('');

  const s = useAsync(async () => {
    const p = new URLSearchParams({ limit: '200' });
    if (status) p.set('status', status);
    if (admin && review) p.set('needs_review', 'true');
    if (admin && dept) p.set('department_id', dept);
    const [list, depts] = await Promise.all([api.get(`/complaints?${p}`), admin ? api.get('/departments') : []]);
    return { list, depts };
  }, [status, review, dept]);

  const rows = useMemo(() => {
    const list = s.data?.list || [];
    const t = q.trim().toLowerCase();
    return t ? list.filter((c) => `${c.code} ${c.title} ${c.location_name}`.toLowerCase().includes(t)) : list;
  }, [s.data, q]);
  const deptName = (id) => s.data?.depts.find((d) => d.id === id)?.name || '—';

  return (
    <>
      <PageHead title={admin ? 'All complaints' : 'My complaints'} sub={user.role === 'staff' ? 'Tasks assigned to you.' : undefined}>
        {user.role !== 'staff' && !admin && <Link className="btn primary" to="/complaints/new">+ New complaint</Link>}
      </PageHead>
      <div className="toolbar">
        <Chips options={['', ...STATUSES]} value={status} onChange={setStatus} label={(o) => (o ? pretty(o) : 'All')} />
      </div>
      <div className="toolbar">
        <input className="search" placeholder="Search by code, title or location" value={q} onChange={(e) => setQ(e.target.value)} />
        {admin && (
          <>
            <select value={dept} onChange={(e) => setDept(e.target.value)} aria-label="Department">
              <option value="">All departments</option>
              {(s.data?.depts || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
            </select>
            <label className="check"><input type="checkbox" checked={review} onChange={(e) => setReview(e.target.checked)} /> Needs review only</label>
          </>
        )}
      </div>
      <Async state={s}>{() => (
        <div className="card table-card">
          {rows.length === 0 ? <Empty>No complaints match.</Empty> : (
            <div className="table-wrap">
              <table>
                <thead><tr><th>Code</th><th>Title</th><th>Location</th><th>Category</th>{admin && <th>Department</th>}<th>Priority</th><th>Status</th><th>Reported</th></tr></thead>
                <tbody>
                  {rows.map((c) => (
                    <tr key={c.id}>
                      <td className="nowrap"><Link to={`/complaints/${c.id}`}>{c.code}</Link></td>
                      <td className="title-cell">
                        <Link to={`/complaints/${c.id}`}>{c.title}</Link>
                        {c.needs_review && <> <Pill color={COLORS.red}>Needs review</Pill></>}
                        {c.escalated && <> <Pill color={COLORS.red}>Escalated</Pill></>}
                        {c.similar_count > 0 && <> <Pill color={COLORS.grey}>+{c.similar_count} similar report{c.similar_count > 1 ? 's' : ''}</Pill></>}
                        {c.duplicate_of_code && <> <Pill color={COLORS.grey}>Merged with {c.duplicate_of_code}</Pill></>}
                      </td>
                      <td>{c.location_name || '—'}</td>
                      <td>{pretty(c.final_category || c.ai_category)}</td>
                      {admin && <td>{deptName(c.department_id)}</td>}
                      <td>{c.final_priority ? <PriorityPill p={c.final_priority} /> : <span className="muted">Pending</span>}</td>
                      <td><StatusPill s={c.status} /></td>
                      <td className="nowrap muted">{fmtDate(c.created_at)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}</Async>
    </>
  );
}
