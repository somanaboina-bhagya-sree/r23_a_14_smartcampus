import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { useSession } from '../session';
import { Field, PageHead, useToast } from '../components/ui';
import { pretty } from '../constants';

export default function Profile() {
  const { user, setUser } = useSession();
  const toast = useToast();
  const [name, setName] = useState(user.name);
  const [phone, setPhone] = useState(user.phone || '');
  const [suggestion, setSuggestion] = useState('');
  const [pw, setPw] = useState({ current: '', next: '', confirm: '' });
  const [pwBusy, setPwBusy] = useState(false);
  const [photoBusy, setPhotoBusy] = useState(false);
  const fileRef = useRef(null);
  const [photoVer, setPhotoVer] = useState(0);
  const canSuggest = user.role === 'student' || user.role === 'faculty';

  useEffect(() => { setName(user.name); setPhone(user.phone || ''); }, [user]);

  const save = async (e) => {
    e.preventDefault();
    try { setUser(await api.patch('/auth/me', { name: name.trim(), phone: phone.trim() })); toast('Profile saved'); }
    catch (x) { toast(x.message, 'error'); }
  };
  const send = async (e) => {
    e.preventDefault();
    try { await api.post('/suggestions', { text: suggestion.trim() }); setSuggestion(''); toast('Thank you for the suggestion!'); }
    catch (x) { toast(x.message, 'error'); }
  };

  const changePassword = async (e) => {
    e.preventDefault();
    if (pw.next !== pw.confirm) return toast('New passwords do not match', 'error');
    if (pw.next.length < 8) return toast('New password must be at least 8 characters', 'error');
    setPwBusy(true);
    try {
      await api.patch('/auth/change-password', { current_password: pw.current, new_password: pw.next });
      setPw({ current: '', next: '', confirm: '' });
      toast('Password changed successfully');
    } catch (x) { toast(x.message, 'error'); } finally { setPwBusy(false); }
  };

  // The photo endpoint needs the Authorization header, so a plain <img src> gets a 401 and
  // the photo never shows. Fetch it as a blob (same as AuthImage) and use an object URL.
  const [photoSrc, setPhotoSrc] = useState(null);
  useEffect(() => {
    let url; let alive = true;
    setPhotoSrc(null);
    if (user.photo_path) {
      api.blob(`/auth/photo/${user.photo_path}?v=${photoVer}`).then((b) => {
        if (alive) { url = URL.createObjectURL(b); setPhotoSrc(url); }
      }).catch(() => alive && setPhotoSrc(null));
    }
    return () => { alive = false; if (url) URL.revokeObjectURL(url); };
  }, [user.photo_path, photoVer]);

  const pickPhoto = () => fileRef.current?.click();
  const uploadPhoto = async (e) => {
    const file = e.target.files?.[0];
    e.target.value = '';
    if (!file) return;
    if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type) || file.size > 5 * 1024 * 1024)
      return toast('Choose a JPEG, PNG or WebP image up to 5 MB', 'error');
    setPhotoBusy(true);
    try {
      const u = await api.upload('/auth/photo', file);
      setPhotoVer((v) => v + 1); // bust the blob cache so the NEW photo shows immediately
      setUser(u);
      toast('Profile photo updated');
    } catch (x) { toast(x.message, 'error'); } finally { setPhotoBusy(false); }
  };
  const removePhoto = async () => {
    if (!window.confirm('Remove your profile photo?')) return;
    setPhotoBusy(true);
    try { setUser(await api.delete('/auth/photo')); setPhotoVer((v) => v + 1); toast('Photo removed'); }
    catch (x) { toast(x.message, 'error'); } finally { setPhotoBusy(false); }
  };

  return (
    <>
      <PageHead title="Profile" />
      <div className="grid two">
        <form className="card" onSubmit={save}>
          <div className="profile-photo-row">
            <div className="avatar" role="img" aria-label="Profile photo">
              {photoSrc
                ? <img src={photoSrc} alt="" onError={(e) => { e.currentTarget.style.display = 'none'; }} />
                : <span>{user.name.trim().charAt(0).toUpperCase() || '?'}</span>}
            </div>
            <div className="stack">
              <div className="btn-row">
                <button type="button" className="btn small" onClick={pickPhoto} disabled={photoBusy}>{user.photo_path ? 'Change photo' : 'Add photo'}</button>
                {user.photo_path && <button type="button" className="btn small danger" onClick={removePhoto} disabled={photoBusy}>✕ Remove photo</button>}
              </div>
              <p className="muted small">JPEG, PNG or WebP up to 5 MB.</p>
            </div>
            <input ref={fileRef} type="file" accept="image/jpeg,image/png,image/webp" hidden onChange={uploadPhoto} />
          </div>
          <dl className="facts">
            {user.roll_no && <div><dt>Roll number</dt><dd>{user.roll_no}</dd></div>}
            {!user.email.endsWith('@students.invalid') && <div><dt>Email</dt><dd>{user.email}</dd></div>}
            <div><dt>Role</dt><dd>{pretty(user.role)}</dd></div>
          </dl>
          <Field label="Name"><input required minLength={2} value={name} onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Phone"><input type="tel" value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
          <button className="btn primary">Save profile</button>
        </form>

        <div className="stack">
          <form className="card" onSubmit={changePassword}>
            <h3>Change password</h3>
            <Field label="Current password"><input required type="password" autoComplete="current-password" value={pw.current} onChange={(e) => setPw({ ...pw, current: e.target.value })} /></Field>
            <Field label="New password" hint="At least 8 characters"><input required type="password" minLength={8} autoComplete="new-password" value={pw.next} onChange={(e) => setPw({ ...pw, next: e.target.value })} /></Field>
            <Field label="Confirm new password"><input required type="password" autoComplete="new-password" value={pw.confirm} onChange={(e) => setPw({ ...pw, confirm: e.target.value })} /></Field>
            <button className="btn primary" disabled={pwBusy}>{pwBusy ? 'Saving…' : 'Change password'}</button>
          </form>
          {canSuggest && (
            <form className="card" onSubmit={send}>
              <h3>Send a suggestion</h3>
              <p className="muted small">Ideas to improve campus facilities or this system.</p>
              <Field label="Your suggestion"><textarea required minLength={5} maxLength={2000} rows={5} value={suggestion} onChange={(e) => setSuggestion(e.target.value)} /></Field>
              <button className="btn">Send</button>
            </form>
          )}
        </div>
      </div>
    </>
  );
}
