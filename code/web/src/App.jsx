import { lazy, Suspense } from 'react';
import { Navigate, Route, Routes } from 'react-router-dom';
import { useSession } from './session';
import Layout from './components/Layout';
import { Spinner } from './components/ui';
import Auth from './pages/Auth';
import Home from './pages/Home';
import ComplaintList from './pages/ComplaintList';
const NewComplaint = lazy(() => import('./pages/NewComplaint')); // loads the map / charts code only when needed
const ComplaintDetail = lazy(() => import('./pages/ComplaintDetail')); // loads the map / charts code only when needed
const CampusMap = lazy(() => import('./pages/CampusMap')); // loads the map / charts code only when needed
import Assistant from './pages/Assistant';
import Notifications from './pages/Notifications';
import Profile from './pages/Profile';
const Analytics = lazy(() => import('./pages/Analytics')); // loads the map / charts code only when needed
import Users from './pages/Users';
import Departments from './pages/Departments';
import Directory from './pages/Directory';

function Guard({ roles, children }) {
  const { user, ready } = useSession();
  if (!ready) return <div className="center full"><Spinner /></div>;
  if (!user) return <Navigate to="/login" replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to="/" replace />;
  return children;
}

const REPORTERS = ['student', 'faculty'];

export default function App() {
  const { ready } = useSession();
  if (!ready) return <div className="center full"><Spinner /></div>;
  return (
    <Suspense fallback={<div className="center full"><Spinner /></div>}>
    <Routes>
      <Route path="/login" element={<Auth key="login" />} />
      <Route path="/register" element={<Auth key="register" initialMode="register" />} />
      <Route element={<Guard><Layout /></Guard>}>
        <Route index element={<Home />} />
        <Route path="complaints" element={<Guard roles={['student', 'faculty', 'admin']}><ComplaintList /></Guard>} />
        <Route path="complaints/new" element={<Guard roles={[...REPORTERS, 'admin']}><NewComplaint /></Guard>} />
        <Route path="complaints/:id" element={<ComplaintDetail />} />
        <Route path="directory" element={<Directory />} />
        <Route path="map" element={<CampusMap />} />
        <Route path="assistant" element={<Guard roles={['student', 'faculty', 'staff', 'admin']}><Assistant /></Guard>} />
        <Route path="notifications" element={<Notifications />} />
        <Route path="profile" element={<Profile />} />
        <Route path="analytics" element={<Guard roles={['admin']}><Analytics /></Guard>} />
        <Route path="users" element={<Guard roles={['admin']}><Users /></Guard>} />
        <Route path="departments" element={<Guard roles={['admin']}><Departments /></Guard>} />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
    </Suspense>
  );
}
