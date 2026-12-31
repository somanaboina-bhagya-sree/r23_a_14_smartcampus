import { useEffect, useState } from 'react';
import { api } from '../api';
import MapView from '../components/MapView';
import { Async, Chips, PageHead, useAsync } from '../components/ui';
import { CAMPUS_VIDEO_ID, CATEGORIES, pretty, priorityColor } from '../constants';

// Explore PACE Institute of Technology and Sciences — the map is locked (maxBounds) to the
// PACE Vallur campus, NH-5 near Valluramma Temple, Ongole, Andhra Pradesh.
// Complaint pins, campus blocks and live map styles all stay inside the college.
export const PACE_CAMPUS = {
  name: 'PACE Institute of Technology and Sciences, Vallur (Ongole)',
  center: [80.043264, 15.430368], // [lng, lat]
  zoom: 16,
  // Bounding box that keeps the view inside the campus (maxBounds: [[west, south],[east, north]])
  bounds: [[80.0365, 15.4255], [80.0500, 15.4355]],
};

// Built-in campus blocks (used if public/campus/places.json is missing). Edit places.json to change them: no code needed.
export const CAMPUS_PLACES = [
  { name: 'Main Academic Block (CSE & IT)', lat: 15.43035, lng: 80.04330, info: 'CSE, CSIT, IT, AI & DS, AI & ML departments and classrooms' },
  { name: 'ECE & EEE Block', lat: 15.43075, lng: 80.04275, info: 'Electronics and Electrical labs and classrooms' },
  { name: 'Mechanical & Civil Block + Workshops', lat: 15.42985, lng: 80.04370, info: 'MECH and Civil departments, drawing halls, workshops' },
  { name: 'Central Library', lat: 15.43055, lng: 80.04385, info: 'Reference books, digital library, reading hall' },
  { name: 'AICTE IDEA Lab', lat: 15.42975, lng: 80.04290, info: 'Innovation and design lab — prototypes and research projects' },
  { name: 'Boys Hostel (PACE)', lat: 15.43120, lng: 80.04430, info: 'On-campus hostel with mess' },
  { name: 'Girls Hostel (PACE)', lat: 15.42940, lng: 80.04460, info: 'On-campus hostel with mess' },
  { name: 'Cafeteria / Food Court', lat: 15.43005, lng: 80.04245, info: 'Canteen, snack counter, juice corner' },
  { name: 'Sports Ground & Courts', lat: 15.42880, lng: 80.04480, info: 'Cricket ground, volleyball / basketball courts, indoor games' },
  { name: 'Main Gate, Security & Car Parking', lat: 15.42870, lng: 80.04240, info: 'NH-5 entrance, security desk and visitor car parking' },
  { name: 'Auditorium / Seminar Halls', lat: 15.43090, lng: 80.04340, info: 'Events, placements and seminars' },
  { name: 'MBA Block', lat: 15.43045, lng: 80.04220, info: 'MBA department and seminar hall' },
];

const isInsideCampus = (lat, lng) => {
  const [[w, s], [e, n]] = PACE_CAMPUS.bounds;
  return lat >= s && lat <= n && lng >= w && lng <= e;
};

export default function CampusMap() {
  const [places, setPlaces] = useState(CAMPUS_PLACES);
  useEffect(() => {
    fetch('/campus/places.json').then((r) => (r.ok ? r.json() : null)).then((j) => {
      const ok = Array.isArray(j) ? j.filter((p) => p && p.name && Number.isFinite(p.lat) && Number.isFinite(p.lng) && isInsideCampus(p.lat, p.lng)) : [];
      if (ok.length) setPlaces(ok);
    }).catch(() => {});
  }, []);
  const [view, setView] = useState('3d');
  const [cat, setCat] = useState('');
  const [styleKey, setStyleKey] = useState('liberty');
  const [showPlaces, setShowPlaces] = useState(true);
  const [pitch, setPitch] = useState(60);
  const [gpsState, setGpsState] = useState(''); // '' | 'busy' | 'on' | 'off-campus'
  const s = useAsync(async () => {
    const [items, hot] = await Promise.all([api.get(`/map/complaints${cat ? `?category=${cat}` : ''}`), api.get('/map/hotspots')]);
    return { items, hot };
  }, [cat]);

  // Live GPS: stream the user's real position onto the campus map (campus-only).
  const toggleGps = () => {
    if (gpsState === 'on') { setGpsState(''); return; }
    if (!navigator.geolocation) return setGpsState('off-campus');
    setGpsState('busy');
    navigator.geolocation.getCurrentPosition(
      (p) => setGpsState(isInsideCampus(p.coords.latitude, p.coords.longitude) ? 'on' : 'off-campus'),
      () => setGpsState('off-campus'),
      { enableHighAccuracy: true, timeout: 8000 },
    );
  };

  return (
    <>
      <PageHead title="Explore PACE Campus" sub="Live 3D map of the PACE Institute of Technology and Sciences campus only — buildings, facilities, live GPS and open complaints inside the college." />

      <div className="btn-row" style={{ marginBottom: 12 }}>
        <button type="button" className={`btn small ${view === '3d' ? 'primary' : ''}`} onClick={() => setView('3d')}>3D campus model</button>
        <button type="button" className={`btn small ${view === 'live' ? 'primary' : ''}`} onClick={() => setView('live')}>Live map (complaints + GPS)</button>
      </div>

      {view === '3d' ? (
        <div className="card flush">
          <iframe src="/campus/3d-map.html" title="PACE campus 3D map" sandbox="allow-scripts" style={{ display: 'block', width: '100%', height: '75vh', minHeight: 420, border: 0 }} />
        </div>
      ) : (<>
      <div className="card map-toolbar">
        <div className="stack" style={{ gap: 8 }}>
          <Chips options={['', ...CATEGORIES.slice(0, 7)]} value={cat} onChange={setCat} label={(o) => (o ? pretty(o) : 'All categories')} />
          <div className="btn-row">
            <label className="muted small" htmlFor="map-style">Live map style:</label>
            <select id="map-style" value={styleKey} onChange={(e) => setStyleKey(e.target.value)}>
              <option value="liberty">Streets + live 3D buildings</option>
              <option value="bright">Bright / light</option>
              <option value="dark">Dark</option>
              <option value="positron">Minimal light</option>
              <option value="osm">Classic OpenStreetMap</option>
            </select>
            <select id="map-pitch" value={pitch} onChange={(e) => setPitch(Number(e.target.value))} aria-label="View tilt">
              <option value={0}>Flat 2D view</option>
              <option value={45}>3D tilt 45°</option>
              <option value={60}>3D tilt 60°</option>
              <option value={75}>3D tilt 75°</option>
            </select>
            <button type="button" className={`btn small ${gpsState === 'on' ? 'primary' : ''}`} onClick={toggleGps}>
              {gpsState === 'on' ? '📍 Live GPS: on (tap to stop)' : gpsState === 'busy' ? '📍 Locating…' : '📍 Show my live GPS position'}
            </button>
            <button type="button" className={`btn small ${showPlaces ? 'primary' : ''}`} onClick={() => setShowPlaces((v) => !v)}>
              {showPlaces ? '🏛 Hide campus blocks' : '🏛 Show campus blocks'}
            </button>
          </div>
          {gpsState === 'off-campus' && <p className="muted small">Live GPS found your position, but it is outside the PACE campus bounds (this map is campus-only). Your dot is hidden for privacy.</p>}
        </div>
      </div>

      <Async state={s}>{({ items, hot }) => (
        <div className="grid map-grid">
          <div className="card flush">
            <MapView
              height={560}
              styleKey={styleKey}
              pitch={pitch}
              maxBounds={PACE_CAMPUS.bounds}
              center={PACE_CAMPUS.center}
              zoom={PACE_CAMPUS.zoom}
              liveGps={gpsState === 'on'}
              markers={[
                ...items.map((m) => ({
                  lat: m.lat, lng: m.lng, color: priorityColor(m.priority), title: m.title,
                  lines: [`${m.code} · ${pretty(m.category)}`, `${pretty(m.status)}${m.priority ? ` · ${pretty(m.priority)} priority` : ''}`],
                })),
                ...(showPlaces ? places.map((p) => ({
                  lat: p.lat, lng: p.lng, color: '#2563EB', title: `🏛 ${p.name}`, lines: [p.info], plain: true, image: p.photo,
                })) : []),
              ]}
            />
          </div>
          <div className="stack">
            <div className="card">
              <h3>PACE campus guide</h3>
              {places.map((p) => <div className="kv" key={p.name}><span>🏛 {p.name}</span></div>)}
              <p className="muted small">Blue pins are campus blocks. Tap any pin on the map for details.</p>
            </div>
            {CAMPUS_VIDEO_ID && (
              <div className="card">
                <h3>PACE campus video tour</h3>
                <div className="map-video">
                  <iframe src={`https://www.youtube-nocookie.com/embed/${CAMPUS_VIDEO_ID}`} title="PACE campus video tour" loading="lazy" allow="encrypted-media; picture-in-picture; fullscreen" allowFullScreen referrerPolicy="strict-origin-when-cross-origin" />
                </div>
                <a className="small" href={`https://youtu.be/${CAMPUS_VIDEO_ID}`} target="_blank" rel="noreferrer">Open on YouTube</a>
              </div>
            )}
            <div className="card">
              <h3>Complaint legend</h3>
              <div className="legend">{['critical', 'high', 'medium', 'low'].map((p) => <span key={p}><i style={{ background: priorityColor(p) }} />{pretty(p)}</span>)}<span><i style={{ background: priorityColor(null) }} />Not yet rated</span></div>
              <p className="muted small">{items.length} open complaint{items.length === 1 ? '' : 's'} pinned on the PACE campus.</p>
            </div>
            <div className="card">
              <h3>Repeated issues</h3>
              {hot.length === 0 ? <p className="muted">No location has three or more complaints yet.</p>
                : hot.slice(0, 8).map((h) => <div className="kv" key={h.location}><span>{h.location}</span><b>{h.count}</b></div>)}
            </div>
          </div>
        </div>
      )}</Async>
      </>)}
    </>
  );
}
