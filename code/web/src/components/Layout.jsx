import { useEffect, useState } from 'react';
import { NavLink, Outlet, useLocation, useNavigate } from 'react-router-dom';
import { api } from '../api';
import { useSession } from '../session';
import { pretty } from '../constants';

const I = {
  home: 'M3 11l9-8 9 8v10a1 1 0 0 1-1 1h-5v-7H9v7H4a1 1 0 0 1-1-1z',
  list: 'M4 6h16M4 12h16M4 18h10',
  plus: 'M12 5v14M5 12h14',
  map: 'M9 4 3 6v14l6-2 6 2 6-2V4l-6 2zM9 4v14M15 6v14',
  bot: 'M12 3v3M6 8h12a2 2 0 0 1 2 2v7a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-7a2 2 0 0 1 2-2zM9 13h.01M15 13h.01',
  bell: 'M6 8a6 6 0 1 1 12 0c0 7 3 8 3 8H3s3-1 3-8M10 20a2 2 0 0 0 4 0',
  user: 'M12 12a4 4 0 1 0 0-8 4 4 0 0 0 0 8M4 21a8 8 0 0 1 16 0',
  chart: 'M4 20V10M10 20V4M16 20v-7M22 20H2',
  users: 'M9 11a4 4 0 1 0 0-8 4 4 0 0 0 0 8M2 21a7 7 0 0 1 14 0M17 3.5a4 4 0 0 1 0 7M22 21a7 7 0 0 0-4-6.3',
  dept: 'M4 21V6l8-3 8 3v15M9 21v-5h6v5M8 10h.01M12 10h.01M16 10h.01',
  out: 'M15 4h4a1 1 0 0 1 1 1v14a1 1 0 0 1-1 1h-4M10 16l-4-4 4-4M6 12h10',
  menu: 'M4 6h16M4 12h16M4 18h16',
};
export const Icon = ({ name, size = 18 }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d={I[name]} />
  </svg>
);

const NAV = {
  admin: [['/', 'Dashboard', 'home'], ['/complaints', 'Complaints', 'list'], ['/analytics', 'Analytics', 'chart'], ['/users', 'Users', 'users'], ['/departments', 'Departments', 'dept'], ['/map', 'Explore PACE map', 'map'], ['/directory', 'HODs & roles', 'users'], ['/assistant', 'PACE AI assistant', 'bot']],
  staff: [['/', 'My tasks', 'home'], ['/map', 'Explore PACE map', 'map'], ['/directory', 'HODs & roles', 'users']],
  student: [['/', 'Home', 'home'], ['/complaints', 'My complaints', 'list'], ['/complaints/new', 'New complaint', 'plus'], ['/map', 'Explore PACE map', 'map'], ['/directory', 'HODs & roles', 'users'], ['/assistant', 'PACE AI assistant', 'bot']],
};
NAV.faculty = NAV.student;

export default function Layout() {
  const { user, logout } = useSession();
  const [open, setOpen] = useState(false);
  const [unread, setUnread] = useState(0);
  const loc = useLocation();
  const nav = useNavigate();

  useEffect(() => { setOpen(false); }, [loc.pathname]);

  useEffect(() => {
    let alive = true;
    const load = () => api.get('/notifications').then((l) => alive && setUnread(l.filter((n) => !n.is_read).length)).catch(() => {});
    load();
    const t = setInterval(load, 45000);
    return () => { alive = false; clearInterval(t); };
  }, [loc.pathname]);

  return (
    <div className={`shell ${open ? 'drawer-open' : ''}`}>
      <aside className="sidebar">
        <div className="brand"><img src="/branding/pace-logo.png" alt="PACE logo" className="brand-logo" /> PACE Campus <b>AI</b><span className="brand-sub">Vallur · Ongole</span></div>
        <nav>
          {NAV[user.role].map(([to, label, icon]) => (
            <NavLink key={to} to={to} end className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
              <Icon name={icon} /> {label}
            </NavLink>
          ))}
        </nav>
        <div className="sidebar-foot">
          <NavLink to="/notifications" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}>
            <Icon name="bell" /> Notifications {unread > 0 && <span className="badge">{unread}</span>}
          </NavLink>
          <NavLink to="/profile" className={({ isActive }) => `nav-link ${isActive ? 'active' : ''}`}><Icon name="user" /> Profile</NavLink>
          <button className="nav-link" onClick={() => { logout(); nav('/login'); }}><Icon name="out" /> Log out</button>
          <div className="who"><div>{user.name}</div><div className="muted">{pretty(user.role)}{user.roll_no ? ` · ${user.roll_no}` : ''}</div></div>
        </div>
      </aside>
      <div className="scrim" onClick={() => setOpen(false)} />
      <div className="main">
        <header className="topbar">
          <button className="icon-btn menu" aria-label="Open menu" onClick={() => setOpen(true)}><Icon name="menu" size={22} /></button>
          <span className="top-brand">PACE Campus <b>AI</b> · PACE</span>
          <span className="spacer" />
          <button className="icon-btn bell" aria-label="Notifications" onClick={() => nav('/notifications')}>
            <Icon name="bell" size={20} />{unread > 0 && <span className="dot">{unread > 9 ? '9+' : unread}</span>}
          </button>
        </header>
        <main className="content"><Outlet /></main>
      </div>
    </div>
  );
}
