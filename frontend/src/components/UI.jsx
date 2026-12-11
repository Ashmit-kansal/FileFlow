import React, { useEffect, useRef, useState } from 'react';

function AnimatedValue({ value }) {
  const str = String(value ?? '');
  const match = str.match(/^(\d+)(%?)$/);
  const target = match ? Number(match[1]) : null;
  const suffix = match ? match[2] : '';

  const [display, setDisplay] = useState(target ?? str);
  const prevTargetRef = useRef(0);

  useEffect(() => {
    if (target === null) {
      setDisplay(str);
      return;
    }

    const reducedMotion =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

    if (reducedMotion) {
      prevTargetRef.current = target;
      setDisplay(target);
      return;
    }

    const start = prevTargetRef.current;
    if (start === target) {
      setDisplay(target);
      return;
    }

    let frameId;
    const duration = 520;
    const startTime = performance.now();

    function tick(now) {
      const elapsed = now - startTime;
      const progress = Math.min(1, elapsed / duration);
      // Ease out cubic for a snappy deceleration
      const eased = 1 - Math.pow(1 - progress, 3);
      const current = Math.round(start + (target - start) * eased);
      setDisplay(current);
      if (progress < 1) {
        frameId = requestAnimationFrame(tick);
      } else {
        prevTargetRef.current = target;
      }
    }

    frameId = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frameId);
  }, [target, str]);

  if (target === null) return str;
  return `${display}${suffix}`;
}

export function Badge({ value }) {
  const slug = String(value || 'unknown')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-|-$/g, '');
  return <span className={'badge ' + slug}>{value}</span>;
}

export function Stat({ label, value, description, icon: Icon, tone = 'teal' }) {
  return (
    <div className={`stat tone-${tone}`}>
      <div className="stat-label">
        <span>{label}</span>
        {Icon && (
          <span className="stat-icon">
            <Icon size={18} />
          </span>
        )}
      </div>
      <strong><AnimatedValue value={value} /></strong>
      <small>{description}</small>
    </div>
  );
}

export function AiScanBar({ label = 'Analyzing…' }) {
  return (
    <div className="ai-scan-bar" role="status" aria-live="polite" aria-label={label}>
      <span className="ai-scan-track" />
    </div>
  );
}

export function ThinkingDots({ label = 'Thinking…' }) {
  return (
    <div className="thinking-dots" role="status" aria-label={label}>
      <span /><span /><span />
      <small>{label}</small>
    </div>
  );
}

export function Empty({ children }) {
  return <div className="empty">{children || 'No records to display.'}</div>;
}

export function Field({ label, children }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}

export function ConfirmBar({ title, detail, confirmLabel = 'Confirm', danger = false, busy = false, onConfirm, onCancel }) {
  return (
    <div className={danger ? 'confirm-bar danger' : 'confirm-bar'} role="alertdialog" aria-label={title}>
      <div>
        <b>{title}</b>
        {detail && <p>{detail}</p>}
      </div>
      <div className="button-row">
        <button type="button" onClick={onCancel} disabled={busy}>Cancel</button>
        <button type="button" className={danger ? 'danger-btn' : 'primary'} onClick={onConfirm} disabled={busy}>
          {busy ? 'Working…' : confirmLabel}
        </button>
      </div>
    </div>
  );
}
