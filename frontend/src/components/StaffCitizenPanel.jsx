import React, { useEffect, useState } from 'react';
import { Sparkles, RefreshCw } from 'lucide-react';
import { api } from '../api';
import { Field } from './UI';

export default function StaffCitizenPanel({ file, user, onChange, prefillDraft = '', prefillSignal = 0 }) {
  const [text, setText] = useState('');
  const [busy, setBusy] = useState(false);
  const [drafting, setDrafting] = useState(false);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const submission = file.submission;

  useEffect(() => {
    if (prefillSignal > 0 && prefillDraft) {
      setText(prefillDraft);
      setMessage('Citizen update draft pre-filled from your "Request information" decision. Review and publish below.');
    }
  }, [prefillSignal]);

  if (!submission) return null;

  async function draftReply() {
    setError('');
    setDrafting(true);
    try {
      const res = await api(`/files/${file.id}/ai-draft-reply`, { method: 'POST' });
      setText(res.draft || '');
    } catch (e) {
      setError(e.message);
    } finally {
      setDrafting(false);
    }
  }

  async function publish(e) {
    e.preventDefault();
    setError('');
    setBusy(true);
    setMessage('');
    try {
      await api(`/staff/submissions/${file.id}/updates`, { method: 'POST', body: { text } });
      setText('');
      setMessage('Published to the citizen’s tracking view.');
      await onChange();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="citizen-context">
      <span className="pill">{submission.kind} · {submission.channel}</span>
      <h3>Citizen submission</h3>
      <p><b>{submission.applicant_name}</b>{submission.phone && ' · ' + submission.phone}</p>
      <p className="preserve-lines">{submission.description}</p>

      <h3>Public messages ({submission.updates.length})</h3>
      {submission.updates.map(u => (
        <div className="log-entry" key={u.id}>
          <b>{u.author_kind}</b>
          <p className="preserve-lines">{u.text}</p>
          <small>{new Date(u.created_at).toLocaleString()}</small>
        </div>
      ))}

      {['officer', 'clerk'].includes(user.role) && file.status === 'Active' && (
        <form onSubmit={publish}>
          <Field label="Update visible to the citizen">
            <textarea
              value={text}
              onChange={e => setText(e.target.value)}
              minLength={3}
              maxLength={2000}
              required
              placeholder="Publish a progress update or ask for missing information. This message is visible to the citizen."
            />
          </Field>
          <div className="button-row">
            <button className="primary" disabled={busy}>Publish citizen update</button>
            <button type="button" onClick={draftReply} disabled={drafting}>
              {drafting ? <RefreshCw size={15} className="spin" /> : <Sparkles size={15} />}
              {drafting ? 'Drafting…' : 'AI draft reply'}
            </button>
          </div>
          <p className="muted">Internal remarks and AI analysis remain private. Stage movements appear automatically in the citizen timeline.</p>
        </form>
      )}

      {error && <div className="error" role="alert">{error}</div>}
      {message && <div className="success" role="status">{message}</div>}
    </section>
  );
}
