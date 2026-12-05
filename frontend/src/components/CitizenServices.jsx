import React, { useState } from 'react';
import { Paperclip, Download } from 'lucide-react';
import { api, fileToUploadPayload } from '../api';
import { Badge, Field } from './UI';

export function PublicStatus({ record }) {
  const statusLabel =
    record.status === 'Resolved' ? 'Resolved' : record.status === 'Rejected' ? 'Rejected' : 'In progress';
  return (
    <section className="public-status">
      <div className="receipt-heading">
        <div>
          <span className="eyebrow">{record.kind} · {record.channel}</span>
          <h3>{record.title}</h3>
          <b>{record.file_id}</b>
        </div>
        <Badge value={statusLabel} />
      </div>
      <p>{record.department} department · Submitted {new Date(record.created_at).toLocaleString()}</p>
      <div className="status-stage">
        <span>Current stage</span>
        <strong>{record.stage}</strong>
      </div>
      {record.description && <p className="preserve-lines">{record.description}</p>}

      {record.documents?.length > 0 && (
        <>
          <h3>Attached documents ({record.documents.length})</h3>
          <ul className="doc-list">
            {record.documents.map(d => (
              <li key={d.id} className="doc-item">
                <div className="doc-item-head">
                  <div>
                    <b><Paperclip size={13} /> {d.filename}</b>
                    <small>{Math.max(1, Math.round(d.size_bytes / 1024))} KB · {new Date(d.created_at).toLocaleDateString()}</small>
                  </div>
                  <a className="text-button" href={`/api/files/${record.file_id}/documents/${d.id}/content`}>
                    <Download size={13} /> Download
                  </a>
                </div>
              </li>
            ))}
          </ul>
        </>
      )}

      <h3>Progress history</h3>
      <div className="timeline">
        {record.movements.map((m, i) => (
          <div key={i}>
            <b>{m.stage}</b>
            <small>{new Date(m.entered_at).toLocaleString()}</small>
          </div>
        ))}
      </div>

      <h3>Messages and updates</h3>
      {record.updates.map(u => (
        <div className="log-entry" key={u.id}>
          <b>{u.author_kind}</b>
          <p className="preserve-lines">{u.text}</p>
          <small>{new Date(u.created_at).toLocaleString()}</small>
        </div>
      ))}
      <p className="muted">
        Only published updates and stage changes are shown. For help without internet access, contact the department with your tracking number.
      </p>
    </section>
  );
}

export function Receipt({ record, onDone }) {
  function download() {
    const instructions = record.access_code
      ? 'Keep this receipt private. Use Track a receipt on the login page with your tracking number and access code, or visit the department. Linking the receipt to an account disables the access code.'
      : `Sign in to your FileFlow Citizen Portal -> My submissions to track updates using tracking number ${record.file_id}.`;
    const text =
      `FILEFLOW RECEIPT\n` +
      `Tracking number: ${record.file_id}\n` +
      (record.access_code ? `Access code: ${record.access_code}\n` : '') +
      `Type: ${record.kind}\n` +
      `Subject: ${record.title}\n` +
      `Department: ${record.department}\n` +
      `Submitted: ${record.created_at}\n\n` +
      `${instructions}\n`;
    const url = URL.createObjectURL(new Blob([text], { type: 'text/plain' }));
    const a = document.createElement('a');
    a.href = url;
    a.download = `${record.file_id}-receipt.txt`;
    a.click();
    URL.revokeObjectURL(url);
  }

  return (
    <section className="panel intake receipt" role="status">
      <span className="pill">Submission registered</span>
      <h2>Your tracking number</h2>
      <strong className="tracking-number">{record.file_id}</strong>
      <p>{record.kind}: {record.title}</p>
      {record.access_code ? (
        <>
          <Field label="Private receipt access code">
            <input readOnly value={record.access_code} />
          </Field>
          <p>
            Give this receipt to the applicant. The code is shown only now. It allows status tracking on the login page and linking this submission to an account.
          </p>
        </>
      ) : (
        <p className="muted">
          Your submission is linked to your citizen account. Click Done to view it in My submissions.
        </p>
      )}
      <div className="button-row">
        <button className="primary" onClick={download}>Download receipt</button>
        <button onClick={() => window.print()}>Print receipt</button>
        <button onClick={onDone}>Done</button>
      </div>
    </section>
  );
}

export function SubmissionForm({ config, assisted = false, departmentId, onCreated }) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  const [attachments, setAttachments] = useState([]);

  async function handleFiles(e) {
    const selectedFiles = Array.from(e.target.files || []).slice(0, 5);
    if (!selectedFiles.length) return;
    setError('');
    try {
      const payloads = await Promise.all(selectedFiles.map(f => fileToUploadPayload(f, true)));
      setAttachments(payloads);
    } catch (err) {
      setError(err.message);
    }
  }

  async function submit(e) {
    e.preventDefault();
    const data = Object.fromEntries(new FormData(e.currentTarget));
    setBusy(true);
    setError('');
    try {
      onCreated(
        await api(assisted ? '/staff/assisted-submissions' : '/citizen/submissions', {
          method: 'POST',
          body: { ...data, department_id: Number(data.department_id), documents: attachments },
        })
      );
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel intake">
      <h3>{assisted ? 'Register on behalf of a citizen' : 'Submit an application or complaint'}</h3>
      <p>
        {assisted
          ? 'Help a walk-in applicant complete their submission. No email address or online account is required.'
          : 'Your submission will go directly to the selected department’s staff queue.'}
      </p>
      <form className="form-grid" onSubmit={submit}>
        {assisted && (
          <>
            <Field label="Applicant name">
              <input name="applicant_name" required minLength={2} maxLength={100} />
            </Field>
            <Field label="Contact phone (optional)">
              <input name="phone" type="tel" maxLength={25} />
            </Field>
          </>
        )}
        <Field label="Submission type">
          <select name="kind">
            <option>Application</option>
            <option>Complaint</option>
          </select>
        </Field>
        <Field label="Department">
          <select name="department_id" defaultValue={departmentId} required>
            {config.departments
              .filter(d => !assisted || d.id === departmentId)
              .map(d => <option key={d.id} value={d.id}>{d.name}</option>)}
          </select>
        </Field>
        <div className="span-two">
          <Field label="Subject">
            <input name="title" required minLength={3} maxLength={160} placeholder="A short description of your request" />
          </Field>
          <Field label="Details">
            <textarea
              name="description"
              required
              minLength={10}
              maxLength={4000}
              placeholder="Describe the service you need or the issue you want resolved."
            />
          </Field>
          <Field label="Supporting documents (optional, up to 5 files: PDF, DOCX, TXT, CSV, PNG/JPG)">
            <input
              type="file"
              multiple
              accept=".txt,.md,.csv,.json,.pdf,.docx,.png,.jpg,.jpeg,.webp"
              onChange={handleFiles}
            />
          </Field>
          {attachments.length > 0 && (
            <small className="muted">Attached: {attachments.map(a => a.filename).join(', ')}</small>
          )}
        </div>
        {error && <div className="error span-two" role="alert">{error}</div>}
        <div className="span-two button-row">
          <button className="primary" disabled={busy}>
            {busy ? 'Submitting…' : assisted ? 'Register and issue receipt' : 'Submit to department'}
          </button>
        </div>
      </form>
    </section>
  );
}

export function ReceiptLookup({ claim = false, onClaimed }) {
  const [record, setRecord] = useState(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [success, setSuccess] = useState('');

  async function submit(e) {
    e.preventDefault();
    setError('');
    setSuccess('');
    setRecord(null);
    setBusy(true);
    try {
      const result = await api(claim ? '/citizen/claim' : '/track', {
        method: 'POST',
        body: Object.fromEntries(new FormData(e.currentTarget)),
      });
      if (claim) {
        setSuccess('Receipt linked. It is now available in My submissions. The receipt access code has been disabled.');
        onClaimed?.();
      } else {
        setRecord(result);
      }
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <>
      <form onSubmit={submit}>
        <Field label="Tracking number">
          <input name="file_id" placeholder="GOV-2026-12345678" required pattern="GOV-[0-9]{4}-[0-9]{4,8}" />
        </Field>
        <Field label="Receipt access code">
          <input name="access_code" required minLength={12} maxLength={100} autoComplete="off" />
        </Field>
        <button className="primary" disabled={busy}>
          {busy ? 'Checking…' : claim ? 'Link receipt to my account' : 'Track submission'}
        </button>
      </form>
      {error && <div className="error" role="alert">{error}</div>}
      {success && <div className="success" role="status">{success}</div>}
      {record && <PublicStatus record={record} />}
    </>
  );
}
