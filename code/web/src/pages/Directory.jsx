import { useEffect, useState } from 'react';
import { PageHead } from '../components/ui';

export default function Directory() {
  const [list, setList] = useState(null);
  const [q, setQ] = useState('');
  useEffect(() => { fetch('/campus/staff.json').then((r) => r.json()).then(setList).catch(() => setList([])); }, []);
  const shown = (list || []).filter((p) => `${p.role} ${p.name} ${p.dept}`.toLowerCase().includes(q.trim().toLowerCase()));
  return (
    <>
      <PageHead title="HODs & roles" sub="Principal, deans and heads of department, as listed on pace.ac.in." />
      <div className="card">
        <input aria-label="Search" placeholder="Search name, role or department" value={q} onChange={(e) => setQ(e.target.value)} />
        {!list ? <p className="muted">Loading…</p> : shown.length === 0 ? <p className="muted">No match.</p>
          : shown.map((p) => <div className="kv" key={p.role + p.dept}><span>{p.role} · {p.dept}</span><b>{p.name}</b></div>)}
      </div>
    </>
  );
}
