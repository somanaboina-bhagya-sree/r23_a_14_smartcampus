import { useState } from 'react';
import { api } from '../api';
import { useSession } from '../session';
import { Async, Field, PageHead, Pill, useAsync, useToast } from '../components/ui';
import { COLORS, pretty } from '../constants';

// Admin user management with SEPARATE lists: students in one tab, staff/faculty/admin in another.
const TABS = [
  { key: 'students', label: 'Students', roles: ['student'] },
  { key: 'staff', label: 'Staff & Faculty', roles: ['staff', 'faculty', 'admin'] },
];

export default function Users() {
  const toast = useToast();
  const { user: me } = useSession();
  const [tab, setTab] = useState('students');
  const s = useAsync(async () => {
    const [students, staff, depts] = await Promise.all([
      api.get('/users?role=student'),
      api.get('/users?role=staff').then((a) => api.get('/users?role=faculty').then((b) => api.get('/users?role=admin').then((c2) => [...a, ...b, ...c2]))),
      api.get('/departments'),
    ]);
    return { students, staff, depts };
  });
  const blank = { name: '', email: '', roll_no: '', password: '', role: 'staff', department_id: '' };
  const [f, setF] = useState(blank);
  const set = (k) => (e) => setF({ ...f, [k]: e.target.value });

  const create = async (e) => {
    e.preventDefault();
    try {
      const isStudent = f.role === 'student';
      await api.post('/users', {
        name: f.name.trim(), password: f.password, role: f.role,
        email: f.email.trim() || null, roll_no: isStudent ? f.roll_no.trim() : null,
        department_id: f.role === 'staff' && f.department_id ? Number(f.department_id) : null,
      });
      setF(blank); toast('Account created'); s.reload();
    } catch (x) { toast(x.message, 'error'); }
  };
  const toggle = async (u) => {
    try { await api.patch(`/users/${u.id}/active?active=${!u.is_active}`); toast(u.is_active ? 'Account deactivated' : 'Account activated'); s.reload(); }
    catch (x) { toast(x.message, 'error'); }
  };

  const activeTab = TABS.find((t) => t.key === tab);
  const rows = tab === 'students' ? (s.data?.students || []) : (s.data?.staff || []);

  const RowTable = ({ list }) => (
    <div className="card table-card">
      <div className="table-wrap"><table>
        <thead><tr><th>Name</th><th>Login ID</th><th>Role</th><th>Department</th><th>Status</th><th /></tr></thead>
        <tbody>{list.map((u) => (
          <tr key={u.id}>
            <td>{u.name}</td><td>{u.roll_no || u.email}</td><td>{pretty(u.role)}</td>
            <td>{(s.data?.depts || []).find((d) => d.id === u.department_id)?.name || '—'}</td>
            <td>{u.is_active === false ? <Pill color={COLORS.red}>Inactive</Pill> : <Pill color={COLORS.green}>Active</Pill>}</td>
            <td className="right">{u.id !== me.id && <button className="btn small" onClick={() => toggle(u)}>{u.is_active === false ? 'Activate' : 'Deactivate'}</button>}</td>
          </tr>
        ))}</tbody>
      </table></div>
      {list.length === 0 && <p className="muted center">No accounts in this list yet.</p>}
    </div>
  );

  return (
    <>
      <PageHead title="Users" sub="Students and staff are listed separately. Public sign-up only creates student and faculty accounts." />
      <form className="card" onSubmit={create}>
        <h3>New account</h3>
        <div className="row4">
          <Field label="Full name"><input required minLength={2} value={f.name} onChange={set('name')} /></Field>
          {f.role === 'student'
            ? <Field label="Roll number"><input required value={f.roll_no} onChange={set('roll_no')} placeholder="e.g. 21CS001" /></Field>
            : <Field label="Gmail / email"><input type="email" required value={f.email} onChange={set('email')} /></Field>}
          <Field label="Temporary password"><input type="password" required minLength={8} maxLength={72} autoComplete="new-password" value={f.password} onChange={set('password')} /></Field>
          <Field label="Role">
            <select value={f.role} onChange={set('role')}>{['staff', 'admin', 'faculty', 'student'].map((r) => <option key={r} value={r}>{pretty(r)}</option>)}</select>
          </Field>
        </div>
        {f.role === 'staff' && (
          <Field label="Department">
            <select value={f.department_id} onChange={set('department_id')}><option value="">None</option>{(s.data?.depts || []).map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}</select>
          </Field>
        )}
        <button className="btn primary">Create account</button>
      </form>

      <div className="seg list-tabs" role="tablist">
        {TABS.map((t) => (
          <button key={t.key} type="button" role="tab" aria-selected={tab === t.key} className={tab === t.key ? 'on' : ''} onClick={() => setTab(t.key)}>
            {t.label}
          </button>
        ))}
      </div>

      <Async state={s}>{() => <RowTable list={rows.filter((u) => activeTab.roles.includes(u.role))} />}</Async>
    </>
  );
}
