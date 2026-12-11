import React, { useState } from 'react';
import { Plus, FileCheck, Files, CheckCircle2 } from 'lucide-react';
import { api } from '../api';
import { Field, Stat } from '../components/UI';
import { SubmissionForm, Receipt } from '../components/CitizenServices';
import FileTable from '../components/FileTable';

function localDatetimeMax() {
  const now = new Date();
  now.setMinutes(now.getMinutes() - now.getTimezoneOffset());
  return now.toISOString().slice(0, 16);
}

export default function Clerk({ files, user, config, onSelect, onChange, view }) {
  const [receipt, setReceipt] = useState(null);
  const [error, setError] = useState('');
  const [message, setMessage] = useState('');
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    const form = e.currentTarget;
    const d = Object.fromEntries(new FormData(form));
    const parsedDate = new Date(d.entered_at);
    if (!d.entered_at || Number.isNaN(parsedDate.getTime())) {
      setError('Please enter a valid stage entry date and time.');
      return;
    }
    if (parsedDate > new Date()) {
      setError('Stage entry time cannot be in the future.');
      return;
    }

    setBusy(true);
    setError('');
    setMessage('');
    try {
      await api('/files', {
        method: 'POST',
        body: { ...d, department_id: Number(d.department_id), entered_at: parsedDate.toISOString() },
      });
      form.reset();
      setMessage('File registered and analysed successfully.');
      await onChange();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  if (view === 'assisted') {
    return receipt ? (
      <Receipt record={receipt} onDone={() => setReceipt(null)} />
    ) : (
      <SubmissionForm
        assisted
        config={config}
        departmentId={user.department_id}
        onCreated={r => {
          setReceipt(r);
          onChange();
        }}
      />
    );
  }

  return (
    <>
      <div className="stats three">
        <Stat label="Department register" value={files.length} description="All recorded files" icon={Files} tone="teal" />
        <Stat label="In processing" value={files.filter(f => f.status === 'Active').length} description="Keep movements up to date" icon={FileCheck} tone="info" />
        <Stat label="Completed" value={files.filter(f => f.status !== 'Active').length} description="Resolved or rejected" icon={CheckCircle2} tone="success" />
      </div>

      {view === 'intake' && (
        <section className="panel intake">
          <div className="panel-heading">
            <div>
              <h3>Register a government file</h3>
              <p>Register a new file and start its intelligence trail.</p>
            </div>
            <Plus />
          </div>
          <form onSubmit={submit} className="form-grid">
            <Field label="File ID">
              <input name="id" placeholder="GOV-2026-0101" pattern="GOV-[0-9]{4}-[0-9]{4,8}" required />
            </Field>
            <Field label="Subject">
              <input name="title" placeholder="Application subject" minLength={3} maxLength={160} required />
            </Field>
            <Field label="Department">
              <select name="department_id" defaultValue={user.department_id}>
                {config.departments.filter(d => d.id === user.department_id).map(d => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </Field>
            <Field label="Current stage">
              <select name="stage">{config.stages.map(s => <option key={s}>{s}</option>)}</select>
            </Field>
            <Field label="Stage entry time">
              <input name="entered_at" type="datetime-local" max={localDatetimeMax()} required />
            </Field>
            <Field label="Public impact">
              <select name="impact">
                <option>Normal</option>
                <option>High</option>
                <option>Critical</option>
              </select>
            </Field>
            <div className="span-two">
              <Field label="Initial remark">
                <textarea name="remark" placeholder="Record missing information, dependencies or verification status…" maxLength={2000} />
              </Field>
            </div>
            <div className="button-row span-two">
              <button className="primary" disabled={busy}>Register and analyse</button>
            </div>
          </form>

          {error && <div className="error" role="alert">{error}</div>}
          {message && <div className="success" role="status">{message}</div>}
        </section>
      )}

      <FileTable
        files={files}
        onSelect={onSelect}
        title="Department file register"
        resetKey={view}
        stages={config.stages}
      />
    </>
  );
}
