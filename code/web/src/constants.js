export const CATEGORIES = ['electrical', 'water_supply', 'infrastructure', 'sanitation', 'hostel', 'it_wifi', 'academic_facilities', 'other'];
export const PRIORITIES = ['low', 'medium', 'high', 'critical'];
export const STATUSES = ['submitted', 'under_review', 'assigned', 'in_progress', 'resolved', 'closed'];

export const CAMPUS = {
  // PACE Institute of Technology and Sciences, Vallur, near Ongole, Andhra Pradesh.
  lat: parseFloat(import.meta.env.VITE_CAMPUS_LAT || '15.430368'),
  lng: parseFloat(import.meta.env.VITE_CAMPUS_LNG || '80.043264'),
};

// YouTube id of the PACE campus video (youtu.be/<id>) shown on the map page. Set to '' to hide it.
export const CAMPUS_VIDEO_ID = import.meta.env.VITE_CAMPUS_VIDEO_ID ?? 'HNf6mrI7vcc';

// Brand: red and black. Priority colours stay distinct (black = critical, red = high) so they are never confused with the brand.
export const COLORS = { ink: '#0B0B0C', brand: '#D71920', amber: '#F59E0B', red: '#D71920', green: '#16A34A', grey: '#52525B' };

export const pretty = (s) => (s ? String(s).replace(/_/g, ' ').replace(/^\w/, (c) => c.toUpperCase()) : '—');

export const priorityColor = (p) =>
  ({ critical: '#111111', high: '#D71920', medium: COLORS.amber, low: COLORS.green })[p] || '#9CA3AF';

export const statusColor = (s) =>
  ({ submitted: '#52525B', under_review: '#7C3AED', assigned: '#2563EB', in_progress: '#C2410C', resolved: COLORS.green, closed: '#9CA3AF' })[s] || '#9CA3AF';

const dt = new Intl.DateTimeFormat(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' });
export const fmtDate = (iso) => {
  if (!iso) return '—';
  // The API returns naive UTC timestamps for some fields; treat them as UTC.
  const hasZone = /([zZ]|[+-]\d\d:?\d\d)$/.test(iso);
  return dt.format(new Date(hasZone ? iso : iso + 'Z'));
};
