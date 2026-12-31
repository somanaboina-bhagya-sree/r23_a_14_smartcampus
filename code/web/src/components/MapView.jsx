import { useEffect, useRef, useState } from 'react';
import maplibregl from 'maplibre-gl';
import 'maplibre-gl/dist/maplibre-gl.css';
import { CAMPUS } from '../constants';

// Free live map styles (no API key). "liberty" shows real 3D buildings from OpenStreetMap.
export const MAP_STYLES = {
  liberty: 'Streets + 3D buildings',
  bright: 'Bright / light',
  positron: 'Minimal light',
  dark: 'Dark',
  osm: 'Classic OpenStreetMap',
};
const STYLE_URLS = {
  liberty: 'https://tiles.openfreemap.org/styles/liberty',
  bright: 'https://tiles.openfreemap.org/styles/bright',
  positron: 'https://tiles.openfreemap.org/styles/positron',
  dark: 'https://tiles.openfreemap.org/styles/dark',
  osm: 'raster_osm',
};
// Used only if a live style cannot be loaded (for example no internet to the tile server).
const FLAT_STYLE = {
  version: 8,
  sources: { osm: { type: 'raster', tiles: ['https://tile.openstreetmap.org/{z}/{x}/{y}.png'], tileSize: 256, maxzoom: 19, attribution: '&copy; OpenStreetMap contributors' } },
  layers: [{ id: 'osm', type: 'raster', source: 'osm' }],
};
const TILT = 60;
const BEARING = -17;

function pinEl(color, big, square) {
  const wrap = document.createElement('div');
  const dot = document.createElement('span');
  dot.className = `pin${big ? ' big' : ''}${square ? ' place' : ''}`;
  dot.style.background = color;
  wrap.appendChild(dot);
  return wrap;
}

function popupBox(m) {
  const box = document.createElement('div');
  const title = document.createElement('strong'); title.textContent = m.title || ''; box.appendChild(title);
  (m.lines || []).forEach((t) => { const d = document.createElement('div'); d.textContent = t; box.appendChild(d); }); // text only, never HTML
  if (typeof m.image === 'string' && m.image.startsWith('/campus/')) { // only our own bundled photos
    const img = document.createElement('img'); img.src = m.image; img.alt = m.title || ''; img.className = 'pop-img'; img.loading = 'lazy'; box.appendChild(img);
  }
  return box;
}

/**
 * Live campus map (MapLibre GL) with switchable styles and optional campus lock.
 *  markers: [{ lat, lng, color, title, lines: [string], plain }]
 *  pin: {lat,lng} one selected point.   onPick(lat, lng): makes the map clickable.
 *  pitch: starting tilt in degrees (60 = 3D, 0 = flat).
 *  maxBounds: [[west,south],[east,north]] keeps the view inside the PACE campus.
 *  center/zoom: initial view.   styleKey: key from MAP_STYLES (switchable at runtime).
 */
export default function MapView({ markers = [], pin = null, onPick, height = 420, zoom = 16.5, pitch = TILT,
                                 maxBounds = null, center = null, styleKey = 'liberty', liveGps = false }) {
  const el = useRef(null);
  const map = useRef(null);
  const pick = useRef(onPick);
  pick.current = onPick;
  const [tilted, setTilted] = useState(pitch > 0);
  const [state, setState] = useState('loading'); // loading | ok | flat | nowebgl
  const firstCenter = center || [CAMPUS.lng, CAMPUS.lat];
  // Parents rebuild the markers array on every render; compare by content so the camera does not jump.
  const markersKey = JSON.stringify(markers);
  const pinKey = pin ? `${pin.lat},${pin.lng}` : '';
  const styleKeyRef = useRef(styleKey);
  const pitchRef = useRef(pitch);
  const gpsMarker = useRef(null);
  const gpsWatch = useRef(null);

  useEffect(() => {
    let m;
    try {
      m = new maplibregl.Map({
        container: el.current, style: STYLE_URLS[styleKeyRef.current] || STYLE_URLS.liberty,
        center: firstCenter, zoom,
        pitch, bearing: pitch ? BEARING : 0, maxPitch: 75, attributionControl: { compact: true },
        maxBounds: maxBounds || undefined,
      });
    } catch {
      setState('nowebgl');
      return undefined;
    }
    map.current = m;
    m.addControl(new maplibregl.NavigationControl({ visualizePitch: true }), 'top-right');
    if (pick.current) m.getCanvas().style.cursor = 'crosshair';
    let loaded = false; let flat = false;
    m.on('load', () => { loaded = true; setState((s) => (s === 'flat' ? s : 'ok')); });
    m.on('error', (e) => {
      // Only a failed style download should switch to the flat map; failed single tiles must not.
      if (!loaded && !flat && !e.sourceId && !e.tile) { flat = true; setState('flat'); m.setStyle(FLAT_STYLE); }
    });
    m.on('click', (e) => { if (pick.current) pick.current(e.lngLat.lat, e.lngLat.lng); });
    return () => { m.remove(); map.current = null; };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Switch the live map style without recreating the map.
  useEffect(() => {
    const m = map.current;
    if (!m || styleKey === styleKeyRef.current) return undefined;
    styleKeyRef.current = styleKey;
    const url = STYLE_URLS[styleKey];
    if (url === 'raster_osm') m.setStyle(FLAT_STYLE);
    else m.setStyle(url);
    return undefined;
  }, [styleKey]);

  // Follow the parent-selected tilt (2D / 45° / 60° / 75°) without recreating the map.
  useEffect(() => {
    const m = map.current;
    if (!m || pitch === pitchRef.current) return undefined;
    pitchRef.current = pitch;
    setTilted(pitch > 0);
    m.easeTo({ pitch, bearing: pitch ? BEARING : 0, duration: 800 });
    return undefined;
  }, [pitch]);

  // Live GPS: stream the user's real position as a moving pulsing dot (campus lock is enforced by the parent).
  useEffect(() => {
    if (!liveGps || !navigator.geolocation) return undefined;
    const m = map.current;
    let alive = true;
    const elDot = document.createElement('div');
    elDot.className = 'gps-dot';
    gpsMarker.current = new maplibregl.Marker({ element: elDot }).setLngLat([CAMPUS.lng, CAMPUS.lat]).addTo(m);
    gpsWatch.current = navigator.geolocation.watchPosition(
      (p) => { if (alive && gpsMarker.current) gpsMarker.current.setLngLat([p.coords.longitude, p.coords.latitude]); },
      () => {},
      { enableHighAccuracy: true, maximumAge: 3000 },
    );
    return () => {
      alive = false;
      if (gpsWatch.current != null) navigator.geolocation.clearWatch(gpsWatch.current);
      gpsWatch.current = null;
      if (gpsMarker.current) { gpsMarker.current.remove(); gpsMarker.current = null; }
    };
  }, [liveGps]);

  useEffect(() => {
    const m = map.current;
    if (!m) return undefined;
    const list = JSON.parse(markersKey);
    const made = list.map((x) => new maplibregl.Marker({ element: pinEl(x.color || '#D71920', false, x.plain) })
      .setLngLat([x.lng, x.lat])
      .setPopup(new maplibregl.Popup({ offset: 16, maxWidth: '260px' }).setDOMContent(popupBox(x)))
      .addTo(m));
    let pinMarker = null;
    if (pinKey) {
      const [la, ln] = pinKey.split(',').map(Number);
      pinMarker = new maplibregl.Marker({ element: pinEl('#D71920', true) }).setLngLat([ln, la]).addTo(m);
      m.easeTo({ center: [ln, la], zoom: Math.max(m.getZoom(), 17), duration: 600 });
    } else if (list.length) {
      const b = new maplibregl.LngLatBounds();
      list.forEach((x) => b.extend([x.lng, x.lat]));
      if (maxBounds) {
        // Campus lock: only fit complaints that fall inside the campus bounds.
        const [w, s0] = maxBounds[0]; const [e, n] = maxBounds[1];
        const inside = list.filter((x) => x.lng >= w && x.lng <= e && x.lat >= s0 && x.lat <= n);
        if (inside.length) { inside.forEach((x) => b.extend([x.lng, x.lat])); m.fitBounds(b, { padding: 60, maxZoom: 17.5, duration: 700 }); }
      } else {
        m.fitBounds(b, { padding: 70, maxZoom: 17.5, duration: 700 });
      }
    }
    return () => { made.forEach((x) => x.remove()); if (pinMarker) pinMarker.remove(); };
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [markersKey, pinKey]);

  const toggle = () => {
    const next = !tilted;
    setTilted(next);
    map.current?.easeTo({ pitch: next ? TILT : 0, bearing: next ? BEARING : 0, duration: 900 });
  };

  return (
    <div className="map-shell" style={{ height }}>
      <div ref={el} className="map" />
      {state !== 'nowebgl' && <button type="button" className="map-toggle" onClick={toggle}>{tilted ? 'Flat 2D' : '3D view'}</button>}
      {state === 'flat' && <div className="map-note">3D buildings could not be loaded (check your internet connection). Showing a flat map.</div>}
      {state === 'nowebgl' && <div className="map-note full">This browser cannot show the 3D map (WebGL is turned off). Try Chrome or Edge, or enable hardware acceleration.</div>}
    </div>
  );
}
