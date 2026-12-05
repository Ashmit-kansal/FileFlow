import React, { useEffect, useState } from 'react';
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid, PieChart, Pie, Cell, Legend } from 'recharts';
import { Files, Activity, ShieldCheck, AlertTriangle, Globe2, Calendar } from 'lucide-react';
import { Stat, Badge, Empty } from '../components/UI';
import { api, reason } from '../api';
import FileTable from '../components/FileTable';
import QueueCopilot from '../components/QueueCopilot';

export default function Monitor({ files, config, onSelect, view }) {
  const [escalations, setEscalations] = useState([]);
  const [connectors, setConnectors] = useState([]);
  const [holidayData, setHolidayData] = useState(null);

  useEffect(() => {
    api('/escalations').then(setEscalations).catch(() => setEscalations([]));
  }, [files.length, view]);

  useEffect(() => {
    api('/integrations/status').then(setConnectors).catch(() => setConnectors([]));
    api('/integrations/holidays?year=2026&country=IN').then(setHolidayData).catch(() => setHolidayData(null));
  }, []);

  const active = files.filter(f => f.status === 'Active');
  const breached = active.filter(f => f.analysis.status === 'Breached');
  const causes = Object.entries(
    active.reduce((a, f) => {
      const k = reason(f.analysis.delay_reason);
      a[k] = (a[k] || 0) + 1;
      return a;
    }, {})
  ).map(([name, value]) => ({ name, value }));

  const departments = config.departments.map(d => ({
    name: d.name,
    active: active.filter(f => f.department_id === d.id).length,
    breached: breached.filter(f => f.department_id === d.id).length,
  }));

  const sig = files.map(f => `${f.id}:${f.stage}:${f.status}:${f.analysis.priority_score}`).join('|');

  return (
    <>
      <div className="stats">
        <Stat label="Total files" value={files.length} description="Across all departments" icon={Files} tone="teal" />
        <Stat label="Active backlog" value={active.length} description="Awaiting workflow completion" icon={Activity} tone="info" />
        <Stat
          label="Within stage SLA"
          value={(active.length ? Math.round(((active.length - breached.length) / active.length) * 100) : 100) + '%'}
          description="Snapshot of active files only"
          icon={ShieldCheck}
          tone="success"
        />
        <Stat label="Breached files" value={breached.length} description="Across configured stage limits" icon={AlertTriangle} tone="danger" />
      </div>

      {view === 'analytics' && (
        <QueueCopilot onSelect={onSelect} breachedCount={breached.length} filesSignature={sig} />
      )}

      <div className="charts">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Department backlog</h3>
              <p>Active files and stage SLA breaches</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={285}>
            <BarChart data={departments} margin={{ right: 24, left: 0, bottom: 10 }}>
              <CartesianGrid strokeDasharray="3 3" vertical={false} />
              <XAxis dataKey="name" />
              <YAxis allowDecimals={false} />
              <Tooltip />
              <Legend />
              <Bar dataKey="active" name="Active files" fill="#4d908a" radius={[6, 6, 0, 0]} />
              <Bar dataKey="breached" name="Breached" fill="#c48752" radius={[6, 6, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3>Probable delay causes</h3>
              <p>Local ML classification of active files</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={285}>
            <PieChart>
              <Pie data={causes} dataKey="value" innerRadius={65} outerRadius={95} paddingAngle={4}>
                {causes.map((c, i) => (
                  <Cell key={c.name} fill={['#4d908a', '#c28e49', '#7780b3', '#bd7a62', '#6291a0'][i % 5]} />
                ))}
              </Pie>
              <Tooltip />
              <Legend />
            </PieChart>
          </ResponsiveContainer>
        </section>
      </div>

      <section className="panel">
        <div className="panel-heading">
          <div>
            <h3>Escalated files</h3>
            <p>Cases explicitly escalated by section officers across departments</p>
          </div>
          <span className="count">{escalations.length} escalated</span>
        </div>
        {escalations.length ? (
          escalations.slice(0, 6).map(e => (
            <button key={e.id} className="alert-row" onClick={() => onSelect(e.file_id)}>
              <AlertTriangle size={18} />
              <div>
                <b>{e.file_id} · {e.title}</b>
                <p>{e.department} · {e.stage} — {e.note}</p>
              </div>
              <Badge value={e.status === 'Active' ? 'Escalated' : e.status} />
              <small>{new Date(e.created_at).toLocaleString()}</small>
            </button>
          ))
        ) : (
          <Empty>No escalations recorded yet.</Empty>
        )}
      </section>

      {view === 'reports' && (
        <section className="panel report-panel">
          <div>
            <h3>Export the current monitoring snapshot</h3>
            <p>File-level title, department, stage, SLA status, impact, priority, delay cause, recommended action and escalation status in CSV format.</p>
          </div>
          <a className="primary" href="/api/reports.csv">Download report</a>
        </section>
      )}

      <div className="charts">
        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3><Globe2 size={17} /> Government APIs &amp; Connectors</h3>
              <p>Live public directories (zero API key) + departmental sandbox adapters</p>
            </div>
            <span className="count">{connectors.length} connected</span>
          </div>
          <div style={{ padding: '0 22px 20px' }}>
            <ul className="doc-list">
              {connectors.map(c => (
                <li key={c.id} className="doc-item">
                  <div className="doc-item-head">
                    <b>{c.name}</b>
                    <Badge value={c.kind.includes('Live') ? 'Active' : 'In progress'} />
                  </div>
                  <small>{c.endpoint} · Fallback: {c.fallback}</small>
                  <p style={{ margin: '6px 0 0', fontSize: 12.5 }}>{c.usage}</p>
                </li>
              ))}
            </ul>
          </div>
        </section>

        <section className="panel">
          <div className="panel-heading">
            <div>
              <h3><Calendar size={17} /> 2026 Gazetted Holiday Calendar (IN)</h3>
              <p>Non-working office days affecting SLA resolution windows</p>
            </div>
            {holidayData && <span className="count">{holidayData.source}</span>}
          </div>
          <div style={{ padding: '0 22px 20px', maxHeight: 280, overflowY: 'auto' }}>
            {holidayData?.holidays?.length ? (
              <ul className="doc-list">
                {holidayData.holidays.slice(0, 12).map((h, i) => (
                  <li key={i} className="doc-item" style={{ padding: '8px 12px' }}>
                    <div className="doc-item-head">
                      <b>{h.localName || h.name}</b>
                      <span className="count">{h.date}</span>
                    </div>
                  </li>
                ))}
              </ul>
            ) : (
              <Empty>Holiday calendar unavailable.</Empty>
            )}
          </div>
        </section>
      </div>

      <FileTable
        files={files}
        onSelect={onSelect}
        title="Cross-department visibility"
        resetKey={view}
        showDepartmentFilter
        departments={config.departments}
        stages={config.stages}
      />
    </>
  );
}
