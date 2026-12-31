import { useEffect, useRef, useState } from 'react';
import { api } from '../api';
import { PageHead } from '../components/ui';

const SUGGESTIONS = ['What are the library timings?', 'How do I report a hostel issue?', 'What is the status of SC-2026-00001?'];

// Render **bold** only; everything else stays plain text (the answer is never injected as HTML).
const Rich = ({ text }) => text.split(/(\*\*[^*]+\*\*)/g).map((p, i) => (p.startsWith('**') && p.endsWith('**') ? <b key={i}>{p.slice(2, -2)}</b> : <span key={i}>{p}</span>));

export default function Assistant() {
  const [msgs, setMsgs] = useState([{ role: 'bot', text: 'Hi! Ask me about campus rules, timings and facilities, or give me a complaint ID (like SC-2026-00001) to check its status.' }]);
  const [q, setQ] = useState('');
  const [busy, setBusy] = useState(false);
  const end = useRef(null);
  useEffect(() => { end.current?.scrollIntoView({ behavior: 'smooth', block: 'end' }); }, [msgs, busy]);

  const ask = async (text) => {
    const question = text.trim();
    if (question.length < 2 || busy) return;
    setMsgs((m) => [...m, { role: 'me', text: question }]); setQ(''); setBusy(true);
    try {
      const r = await api.post('/chatbot/ask', { question });
      setMsgs((m) => [...m, { role: 'bot', text: r.answer, sources: r.sources, mode: r.mode }]);
    } catch (e) { setMsgs((m) => [...m, { role: 'bot', text: e.message, error: true }]); } finally { setBusy(false); }
  };

  return (
    <>
      <PageHead title="PACE College AI assistant" sub="Answers come from approved campus documents. It can also look up your own complaints." />
      <div className="card chat">
        <div className="chat-log">
          {msgs.map((m, i) => (
            <div key={i} className={`bubble ${m.role} ${m.error ? 'err' : ''}`}>
              <div className="prewrap"><Rich text={m.text} /></div>
              {m.sources?.length > 0 && <div className="sources">Sources: {m.sources.join(', ')}</div>}
              {m.mode === 'retrieval_only' && <div className="sources">AI generation is off, showing text from campus documents.</div>}
            </div>
          ))}
          {busy && <div className="bubble bot"><span className="typing"><i /><i /><i /></span></div>}
          <div ref={end} />
        </div>
        {msgs.length < 2 && <div className="chips">{SUGGESTIONS.map((s) => <button key={s} className="chip" onClick={() => ask(s)}>{s}</button>)}</div>}
        <form className="chat-input" onSubmit={(e) => { e.preventDefault(); ask(q); }}>
          <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="Type your question…" maxLength={1000} aria-label="Your question" />
          <button className="btn primary" disabled={busy || q.trim().length < 2}>Send</button>
        </form>
      </div>
    </>
  );
}
