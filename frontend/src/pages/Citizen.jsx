import React, { useEffect, useState } from 'react';
import { Search, Files, Clock, CheckCircle2, Upload, MapPin } from 'lucide-react';
import { api, fileToUploadPayload } from '../api';
import { Badge, Field, Empty, Stat } from '../components/UI';
import { PublicStatus, Receipt, SubmissionForm, ReceiptLookup } from '../components/CitizenServices';

function Profile({ onProfile }) {
  const [profile, setProfile] = useState(null);
  const [error, setError] = useState('');
  const [saved, setSaved] = useState(false);
  const [busy, setBusy] = useState(false);
  const [locality, setLocality] = useState('');
  const [pin, setPin] = useState('');
  const [pinSource, setPinSource] = useState('');
  const [pinBusy, setPinBusy] = useState(false);

  useEffect(() => {
    api('/citizen/profile')
      .then(p => {
        setProfile(p);
        setLocality(p.locality || '');
      })
      .catch(e => setError(e.message));
  }, []);

  async function lookupPin() {
    if (!/^\d{6}$/.test(pin.trim())) {
      setError('Enter a valid 6-digit PIN code (e.g. 110001 or 201001).');
      return;
    }
    setPinBusy(true);
    setError('');
    try {
      const res = await api(`/integrations/pincode/${pin.trim()}`);
      setLocality(res.locality || '');
      setPinSource(`${res.district}, ${res.state} (${res.source})`);
    } catch (e) {
      setError(e.message);
    } finally {
      setPinBusy(false);
    }
  }

  async function save(e) {
    e.preventDefault();
    setError('');
    setSaved(false);
    setBusy(true);
    try {
      const data = await api('/citizen/profile', {
        method: 'PUT',
        body: Object.fromEntries(new FormData(e.currentTarget)),
      });
      setProfile(data);
      onProfile(data);
      setSaved(true);
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="panel intake">
      <h3>My profile</h3>
      <p>Your contact details help staff follow up. They are not displayed in public receipt tracking.</p>
      {profile && (
        <form onSubmit={save} className="form-grid">
          <Field label="Full name">
            <input name="name" defaultValue={profile.name} minLength={2} maxLength={100} required />
          </Field>
          <Field label="Email address">
            <input value={profile.email} readOnly />
          </Field>
          <Field label="Phone (optional)">
            <input name="phone" defaultValue={profile.phone} maxLength={25} type="tel" />
          </Field>
          <Field label="PIN code auto-fill (India Post API)">
            <div className="qa-form">
              <input value={pin} onChange={e => setPin(e.target.value)} placeholder="6-digit PIN (e.g. 201001)" maxLength={6} />
              <button type="button" onClick={lookupPin} disabled={pinBusy}>
                <MapPin size={14} /> {pinBusy ? 'Checking…' : 'Lookup PIN'}
              </button>
            </div>
            {pinSource && <span className="hint-text">{pinSource}</span>}
          </Field>
          <Field label="Locality (optional)">
            <input name="locality" value={locality} onChange={e => setLocality(e.target.value)} maxLength={160} />
          </Field>
          <div className="span-two">
            <button className="primary" disabled={busy}>Save profile</button>
          </div>
        </form>
      )}
      {error && <div className="error" role="alert">{error}</div>}
      {saved && <div className="success" role="status">Profile saved. Previously submitted details remain part of their original record.</div>}
    </section>
  );
}

export default function Citizen({ files, config, view, onChange, onProfile, onNavigate }) {
  const [receipt, setReceipt] = useState(null);
  const [selected, setSelected] = useState(null);
  const [query, setQuery] = useState('');
  const [filter, setFilter] = useState('All');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [message, setMessage] = useState('');
  const [uploadNotice, setUploadNotice] = useState('');

  const record = files.find(f => f.file_id === selected);

  async function reply(e) {
    e.preventDefault();
    setBusy(true);
    setError('');
    try {
      await api(`/citizen/submissions/${selected}/messages`, { method: 'POST', body: { text: message } });
      setMessage('');
      await onChange();
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(false);
    }
  }

  async function attachDocument(e) {
    const f = e.target.files?.[0];
    if (!f || !selected) return;
    setUploading(true);
    setError('');
    setUploadNotice('');
    try {
      const payload = await fileToUploadPayload(f, true);
      await api(`/citizen/submissions/${selected}/documents`, { method: 'POST', body: payload });
      setUploadNotice(`Uploaded "${f.name}" to your submission.`);
      await onChange();
    } catch (err) {
      setError(err.message);
    } finally {
      setUploading(false);
      e.target.value = '';
    }
  }

  useEffect(() => {
    setReceipt(null);
    setError('');
    setUploadNotice('');
    if (view !== 'submissions') setSelected(null);
  }, [view]);

  if (view === 'profile') return <Profile onProfile={onProfile} />;

  if (view === 'claim') {
    return (
      <section className="panel intake">
        <h3>Link a clerk-assisted submission</h3>
        <p>Use the tracking number and private access code on the receipt given to you by the clerk. Once linked, use your account to track it.</p>
        <ReceiptLookup claim onClaimed={onChange} />
      </section>
    );
  }

  if (receipt) {
    return (
      <Receipt
        record={receipt}
        onDone={() => {
          const createdId = receipt.file_id;
          setReceipt(null);
          setSelected(createdId);
          onNavigate?.('submissions');
        }}
      />
    );
  }

  if (view === 'submit') {
    return (
      <SubmissionForm
        config={config}
        onCreated={r => {
          setReceipt(r);
          onChange();
        }}
      />
    );
  }

  const visible = files.filter(
    f => (f.title + ' ' + f.file_id).toLowerCase().includes(query.toLowerCase()) && (filter === 'All' || f.kind === filter)
  );

  return (
    <>
      <div className="stats three">
        <Stat label="My submissions" value={files.length} description="Applications and complaints" icon={Files} tone="teal" />
        <Stat label="In progress" value={files.filter(f => f.status === 'Active').length} description="Being processed by your department" icon={Clock} tone="info" />
        <Stat label="Resolved" value={files.filter(f => f.status === 'Resolved').length} description="Completed by an authorised officer" icon={CheckCircle2} tone="success" />
      </div>

      <div className="citizen-columns">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>My applications and complaints</h3>
              <p>Choose a submission to see its progress and messages.</p>
            </div>
          </div>
          <div className="filters">
            <div className="search">
              <Search size={18} />
              <input
                aria-label="Search my submissions"
                value={query}
                onChange={e => setQuery(e.target.value)}
                placeholder="Search subject or tracking number"
              />
            </div>
            <select aria-label="Submission type filter" value={filter} onChange={e => setFilter(e.target.value)}>
              {['All', 'Application', 'Complaint'].map(s => <option key={s}>{s}</option>)}
            </select>
          </div>
          {visible.map((f, idx) => (
            <button
              className={'submission-card ' + (selected === f.file_id ? 'selected' : '')}
              style={{ '--row-i': idx }}
              key={f.file_id}
              onClick={() => {
                setSelected(f.file_id);
                setMessage('');
                setError('');
                setUploadNotice('');
              }}
            >
              <div>
                <span className="eyebrow">{f.kind}</span>
                <h3>{f.title}</h3>
                <b>{f.file_id}</b>
                <p>{f.department} · {f.stage}</p>
              </div>
              <Badge value={f.status === 'Resolved' ? 'Resolved' : f.status === 'Rejected' ? 'Rejected' : 'In progress'} />
            </button>
          ))}
          {!visible.length && (
            <Empty>
              {files.length
                ? 'No matching submissions.'
                : 'No submissions yet. Choose New submission to get started, or link a receipt from a clerk.'}
            </Empty>
          )}
        </section>

        {record && (
          <section className="panel intake citizen-detail-enter" key={record.file_id}>
            <PublicStatus record={record} />
            {record.status === 'Active' && (
              <>
                <div style={{ margin: '14px 0' }}>
                  <label className="upload-button">
                    <Upload size={15} /> {uploading ? 'Uploading…' : 'Upload supporting document'}
                    <input
                      type="file"
                      accept=".txt,.md,.csv,.json,.pdf,.docx,.png,.jpg,.jpeg,.webp"
                      onChange={attachDocument}
                      disabled={uploading}
                    />
                  </label>
                  {uploadNotice && <div className="success" role="status">{uploadNotice}</div>}
                </div>
                <form onSubmit={reply}>
                  <Field label="Send information to the department">
                    <textarea
                      value={message}
                      onChange={e => setMessage(e.target.value)}
                      minLength={3}
                      maxLength={2000}
                      required
                      placeholder="Reply to a request or add a clarification. Do not include sensitive identity numbers."
                    />
                  </Field>
                  <button disabled={busy} className="primary">Send message</button>
                </form>
              </>
            )}
            {error && <div className="error" role="alert">{error}</div>}
          </section>
        )}
      </div>
    </>
  );
}
