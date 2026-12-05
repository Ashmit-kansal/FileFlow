import React, { useEffect, useState } from 'react';
import { Sparkles, RefreshCw, ArrowRight } from 'lucide-react';
import { api } from '../api';

export default function QueueCopilot({ onSelect, breachedCount, filesSignature = '' }) {
  const [triage, setTriage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');

  async function run() {
    setBusy(true);
    setError('');
    try {
      setTriage(await api('/ai/triage', { method: 'POST' }));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  // Automatically invalidate/refresh queue triage when files move or resolve
  useEffect(() => {
    if (triage) {
      run();
    }
  }, [filesSignature]);

  return (
    <section className="insight-strip copilot-banner">
      <div className="copilot-top">
        <span className="insight-icon"><Sparkles /></span>
        <div className="copilot-copy">
          <b>{triage ? triage.headline : 'Queue intelligence & bottleneck triage'}</b>
          <p>
            {triage
              ? triage.summary
              : `${breachedCount} active files have crossed their stage SLA. Generate an instant bottleneck briefing across your queue.`}
          </p>
        </div>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? <RefreshCw size={15} className="spin" /> : <Sparkles size={15} />}
          {busy ? 'Analyzing…' : triage ? 'Refresh briefing' : 'Analyze queue'}
        </button>
      </div>
      {error && <div className="error" role="alert">{error}</div>}
      {triage?.fallback_notice && <small className="muted">{triage.fallback_notice}</small>}
      {triage?.top_cases?.length > 0 && (
        <div className="triage-cases">
          {triage.top_cases.map(c => (
            <button key={c.id} className="triage-pill" onClick={() => onSelect(c.id)}>
              <div className="triage-meta">
                <b>{c.id}</b>
                <span>{c.title}</span>
                <small>{c.stage} · {c.recommended_action}</small>
              </div>
              <div className="triage-right">
                <span className="score-chip">{c.priority_score}</span>
                <ArrowRight size={14} />
              </div>
            </button>
          ))}
        </div>
      )}
    </section>
  );
}
