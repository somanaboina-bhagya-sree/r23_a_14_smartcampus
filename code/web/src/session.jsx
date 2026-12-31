import { createContext, useCallback, useContext, useEffect, useMemo, useState } from 'react';
import { api, getToken, setToken, setUnauthorizedHandler } from './api';

const Ctx = createContext(null);
export const useSession = () => useContext(Ctx);

export function SessionProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(!getToken());

  const logout = useCallback(() => { setToken(null); setUser(null); }, []);

  useEffect(() => {
    setUnauthorizedHandler(logout);
    if (getToken()) {
      api.get('/auth/me').then(setUser).catch(() => setToken(null)).finally(() => setReady(true));
    }
  }, [logout]);

  const value = useMemo(() => ({
    user, ready, logout, setUser,
    // payload: { email | roll_no, password, portal }
    login: async (payload) => {
      const r = await api.post('/auth/login', payload);
      setToken(r.access_token); setUser(r.user); return r.user;
    },
    register: async (payload) => {
      const r = await api.post('/auth/register', payload);
      setToken(r.access_token); setUser(r.user); return r.user;
    },
  }), [user, ready, logout]);

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>;
}
