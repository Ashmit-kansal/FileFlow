import React from 'react';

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
      <strong>{value}</strong>
      <small>{description}</small>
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
