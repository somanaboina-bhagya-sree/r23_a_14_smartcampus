import { useState } from 'react';
import { api } from '../api';
import { Async, Empty, PageHead, useAsync, useToast } from '../components/ui';

export default function Departments() {
  const toast = useToast();
  const s = useAsync(async () => {
    const [depts, staff] = await Promise.all([api.get('/departments'), api.get('/users?role=staff')]);
    return { depts, staff };
  });
  const [name, setName] = useState('');

  const add = async (e) => {
    e.preventDefault();
    try { await api.post('/departments', { name: name.trim() }); setName(''); toast('Department added'); s.reload(); }
    catch (x) { toast(x.message, 'error'); }
  };
  return (
    <>
      <PageHead title="Departments" sub="Complaints are routed to a department from the final category." />
      <form className="card inline-form" onSubmit={add}>
        <input required minLength={2} maxLength={100} placeholder="New department name" value={name} onChange={(e) => setName(e.target.value)} aria-label="Department name" />
        <button className="btn primary">Add department</button>
      </form>
      <Async state={s}>{({ depts, staff }) => (
        <div className="card">
          {depts.length === 0 ? <Empty>No departments yet.</Empty> : depts.map((d) => {
            const members = staff.filter((u) => u.department_id === d.id);
            return (
              <div className="row-link static" key={d.id}>
                <div className="row-main"><div className="row-title">{d.name}</div><div className="muted small">{members.length ? members.map((m) => m.name).join(', ') : 'No staff assigned'}</div></div>
                <span className="muted small">{members.length} staff</span>
              </div>
            );
          })}
        </div>
      )}</Async>
    </>
  );
}
