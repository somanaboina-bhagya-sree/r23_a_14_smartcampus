import { Bar, BarChart, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis, Legend } from 'recharts';
import { api } from '../api';
import { Async, Empty, PageHead, Stat, useAsync } from '../components/ui';
import { COLORS, pretty, priorityColor } from '../constants';

const toRows = (o) => Object.entries(o || {}).map(([name, value]) => ({ name, value }));

function Chart({ title, rows, children }) {
  return (
    <div className="card">
      <h3>{title}</h3>
      {rows.length === 0 || rows.every((r) => !r.value) ? <Empty>No data yet.</Empty> : <div className="chart"><ResponsiveContainer width="100%" height="100%">{children}</ResponsiveContainer></div>}
    </div>
  );
}

export default function Analytics() {
  const s = useAsync(() => api.get('/analytics/summary'));
  return (
    <>
      <PageHead title="Analytics" sub="How complaints are distributed and how fast they are resolved." />
      <Async state={s}>{(d) => {
        const dept = toRows(d.by_department).map((r) => ({ ...r, name: r.name.replace(' Department', '') }));
        const pri = toRows(d.by_priority).map((r) => ({ ...r, name: pretty(r.name) }));
        const cat = toRows(d.by_category).map((r) => ({ ...r, name: pretty(r.name) }));
        const mon = toRows(d.monthly);
        return (
          <>
            <div className="grid stats four">
              <Stat label="Total" value={d.total} color={COLORS.ink} />
              <Stat label="Pending" value={d.pending} color={COLORS.amber} />
              <Stat label="Resolved" value={d.resolved} color={COLORS.green} />
              <Stat label="Avg resolution (h)" value={d.avg_resolution_hours} color={COLORS.brand} />
            </div>
            <div className="grid two">
              <Chart title="By department" rows={dept}>
                <BarChart data={dept} layout="vertical" margin={{ left: 20 }}><CartesianGrid strokeDasharray="3 3" horizontal={false} /><XAxis type="number" allowDecimals={false} /><YAxis type="category" dataKey="name" width={120} tick={{ fontSize: 12 }} /><Tooltip /><Bar dataKey="value" name="Complaints" fill={COLORS.brand} radius={[0, 4, 4, 0]} /></BarChart>
              </Chart>
              <Chart title="By priority" rows={pri}>
                <PieChart><Pie data={pri} dataKey="value" nameKey="name" outerRadius={90} label>{pri.map((r) => <Cell key={r.name} fill={priorityColor(r.name.toLowerCase())} />)}</Pie><Tooltip /><Legend /></PieChart>
              </Chart>
              <Chart title="By category" rows={cat}>
                <BarChart data={cat} margin={{ bottom: 30 }}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" tick={{ fontSize: 11 }} interval={0} angle={-25} textAnchor="end" height={60} /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="value" name="Complaints" fill={COLORS.ink} radius={[4, 4, 0, 0]} /></BarChart>
              </Chart>
              <Chart title="Monthly complaints" rows={mon}>
                <BarChart data={mon}><CartesianGrid strokeDasharray="3 3" vertical={false} /><XAxis dataKey="name" /><YAxis allowDecimals={false} /><Tooltip /><Bar dataKey="value" name="Complaints" fill={COLORS.grey} radius={[4, 4, 0, 0]} /></BarChart>
              </Chart>
            </div>
            <div className="card table-card">
              <div className="card-head"><h3>Staff performance</h3></div>
              {d.staff_performance.length === 0 ? <Empty>No staff accounts yet.</Empty> : (
                <div className="table-wrap"><table>
                  <thead><tr><th>Name</th><th>Assigned</th><th>Resolved</th><th>Avg rating</th></tr></thead>
                  <tbody>{d.staff_performance.map((p) => <tr key={p.name}><td>{p.name}</td><td>{p.assigned}</td><td>{p.resolved}</td><td>{p.avg_rating == null ? '—' : `★ ${p.avg_rating}`}</td></tr>)}</tbody>
                </table></div>
              )}
            </div>
          </>
        );
      }}</Async>
    </>
  );
}
