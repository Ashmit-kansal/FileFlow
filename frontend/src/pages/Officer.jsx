import React from 'react';
import { AlertTriangle, Clock, Files, CheckCircle2 } from 'lucide-react';
import { Stat } from '../components/UI';
import FileTable from '../components/FileTable';
import QueueCopilot from '../components/QueueCopilot';

export default function Officer({ files, config, onSelect, view }) {
  const active = files.filter(f => f.status === 'Active');
  const breached = active.filter(f => f.analysis.status === 'Breached');
  const risk = active.filter(f => f.analysis.status === 'At risk');
  const closed = files.length - active.length;
  const sig = files.map(f => `${f.id}:${f.stage}:${f.status}:${f.analysis.priority_score}`).join('|');

  return (
    <>
      <div className="stats">
        <Stat label="Active files" value={active.length} description="In your department" icon={Files} tone="info" />
        <Stat label="SLA breached" value={breached.length} description="Immediate review recommended" icon={AlertTriangle} tone="danger" />
        <Stat label="Approaching SLA" value={risk.length} description="Act before the deadline" icon={Clock} tone="warning" />
        <Stat label="Closed files" value={closed} description="Resolved or rejected" icon={CheckCircle2} tone="success" />
      </div>

      {view === 'overview' && (
        <QueueCopilot onSelect={onSelect} breachedCount={breached.length} filesSignature={sig} />
      )}

      <FileTable
        files={view === 'queue' ? active : files}
        onSelect={onSelect}
        title={view === 'queue' ? 'Your action queue' : 'Priority file overview'}
        resetKey={view}
        stages={config.stages}
        allowResolvedFilter={view !== 'queue'}
      />
    </>
  );
}
