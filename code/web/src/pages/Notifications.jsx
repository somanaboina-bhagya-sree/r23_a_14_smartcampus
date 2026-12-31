import { useNavigate } from 'react-router-dom';
import { api } from '../api';
import { Async, Empty, PageHead, useAsync } from '../components/ui';
import { fmtDate } from '../constants';

const isUrgent = (n) => /^(IMMEDIATE ACTION|HIGH PRIORITY)/i.test(n.title);

export default function Notifications() {
  const nav = useNavigate();
  const s = useAsync(() => api.get('/notifications'));
  const open = async (n) => {
    if (!n.is_read) await api.post(`/notifications/${n.id}/read`).catch(() => {});
    if (n.complaint_id) nav(`/complaints/${n.complaint_id}`); else s.reload();
  };
  const readAll = async (list) => {
    await Promise.all(list.filter((n) => !n.is_read).map((n) => api.post(`/notifications/${n.id}/read`).catch(() => {})));
    s.reload();
  };
  return (
    <>
      <PageHead title="Notifications">
        {s.data?.some((n) => !n.is_read) && <button className="btn" onClick={() => readAll(s.data)}>Mark all as read</button>}
      </PageHead>
      <Async state={s}>{(list) => (
        <div className="card">
          {list.length === 0 ? <Empty>No notifications yet.</Empty> : list.map((n) => (
            <button key={n.id} className={`row-link notif ${n.is_read ? '' : 'unread'} ${isUrgent(n) ? 'urgent' : ''}`} onClick={() => open(n)}>
              <span className="udot" />
              <div className="row-main"><div className="row-title">{isUrgent(n) ? '🚨 ' : ''}{n.title}</div><div className="muted small">{n.body}</div></div>
              <div className="muted small nowrap">{fmtDate(n.created_at)}</div>
            </button>
          ))}
        </div>
      )}</Async>
    </>
  );
}
