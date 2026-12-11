import React, { useEffect, useState } from 'react';
import { Sparkles, RefreshCw, Layers, Building2, Compass, GitBranch } from 'lucide-react';
import { api } from '../api';
import { AiScanBar } from './UI';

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

  const maxStageCount = Math.max(1, ...(triage?.stage_hotspots || []).map(s => s.active));

  return (
    <section className={`insight-strip copilot-banner${busy ? ' is-busy' : ''}`}>
      <div className="copilot-top">
        <span className="insight-icon"><Sparkles /></span>
        <div className="copilot-copy">
          <b>{triage ? triage.headline : 'Where delays are building up'}</b>
          <p>
            {triage
              ? triage.summary
              : `${breachedCount} active files are past their time limit. See the main delay reasons, crowded stages, and departments holding things up.`}
          </p>
        </div>
        <button className="primary" onClick={run} disabled={busy}>
          {busy ? <RefreshCw size={15} className="spin" /> : <Sparkles size={15} />}
          {busy ? 'Checking…' : triage ? 'Refresh summary' : 'Analyze queue'}
        </button>
      </div>

      {busy && <AiScanBar label="Analyzing queue bottlenecks…" />}
      {error && <div className="error" role="alert">{error}</div>}
      {triage?.fallback_notice && <small className="muted">{triage.fallback_notice}</small>}

      {triage && (
        <>
          {triage.recommended_focus && (
            <div className="triage-focus">
              <Compass size={16} />
              <div>
                <small>SUGGESTED NEXT STEP</small>
                <span>{triage.recommended_focus}</span>
              </div>
            </div>
          )}

          <div className="triage-insights">
            <div className="triage-card triage-clusters-card" style={{ '--row-i': 0 }}>
              <div className="triage-card-head">
                <GitBranch size={15} />
                <span>Main reasons for delays</span>
              </div>
              {triage.clusters?.length ? (
                <ul className="triage-list divided">
                  {triage.clusters.map(c => (
                    <li key={c.key} className="cluster-row">
                      <div className="cluster-top">
                        <b>{c.label}</b>
                        <span className="count">
                          {c.count} {c.count === 1 ? 'file' : 'files'}
                          {c.breached ? ` · ${c.breached} overdue` : ''}
                        </span>
                      </div>
                      <small>{c.batch_action} · avg {c.avg_sla_load}x time limit</small>
                      <div className="file-chip-row">
                        {c.file_ids.map(fid => (
                          <button key={fid} type="button" className="mini-file-chip" onClick={() => onSelect(fid)}>
                            {fid}
                          </button>
                        ))}
                      </div>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="muted">No active delay clusters detected.</p>
              )}
            </div>

            <div className="triage-side-stack">
              <div className="triage-card" style={{ '--row-i': 1 }}>
                <div className="triage-card-head-row">
                  <div className="triage-card-head">
                    <Layers size={15} />
                    <span>Stages with a backlog</span>
                  </div>
                  <span className="hotspot-legend">
                    <i><b className="dot-breach" />Overdue</i>
                    <i><b className="dot-active" />On time</i>
                  </span>
                </div>
                {triage.stage_hotspots?.length ? (
                  <ul className="triage-list">
                    {triage.stage_hotspots.map(s => {
                      const totalPct = Math.round((s.active / maxStageCount) * 100);
                      const breachedPct = s.active ? Math.round((s.breached / s.active) * 100) : 0;
                      return (
                        <li key={s.stage} className="hotspot-row">
                          <div className="cluster-top">
                            <b>{s.stage}</b>
                            <small>{s.active} active · {s.breached} overdue</small>
                          </div>
                          <div className="hotspot-track" title={`${s.active} active, ${s.breached} breached`}>
                            <div className="hotspot-fill" style={{ '--target-w': `${totalPct}%` }}>
                              {s.breached > 0 && <span className="hotspot-breach" style={{ width: `${breachedPct}%` }} />}
                            </div>
                          </div>
                        </li>
                      );
                    })}
                  </ul>
                ) : (
                  <p className="muted">No stage congestion right now.</p>
                )}
              </div>

              <div className="triage-card" style={{ '--row-i': 2 }}>
                <div className="triage-card-head">
                  <Building2 size={15} />
                  <span>Waiting on other departments</span>
                </div>
                {triage.blockers?.length ? (
                  <ul className="triage-list divided">
                    {triage.blockers.map(b => (
                      <li key={b.department} className="cluster-row">
                        <div className="cluster-top">
                          <b>{b.department}</b>
                          <span className="count">{b.count} waiting</span>
                        </div>
                        <small>Waiting for their clearance or input</small>
                        <div className="file-chip-row">
                          {b.file_ids.map(fid => (
                            <button key={fid} type="button" className="mini-file-chip" onClick={() => onSelect(fid)}>
                              {fid}
                            </button>
                          ))}
                        </div>
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted" style={{ margin: 0 }}>
                    No external department dependencies detected. Delays are within your own workflow stages.
                  </p>
                )}
              </div>
            </div>
          </div>
        </>
      )}
    </section>
  );
}
