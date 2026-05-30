import { useState, useEffect } from 'react';
import {
  getOverviewStats,
  getRecentIncidents,
  getTimeline,
  getIncidentById,
} from '../api/index';

export default function Dashboard() {
  const [stats, setStats] = useState(null);
  const [incidents, setIncidents] = useState([]);
  const [timeline, setTimeline] = useState([]);
  const [selectedIncident, setSelectedIncident] = useState(null);
  const [statusFilter, setStatusFilter] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    loadAll();
  }, []);

  async function loadAll() {
    setLoading(true);
    setError('');
    try {
      const [statsRes, incRes, timeRes] = await Promise.all([
        getOverviewStats(),
        getRecentIncidents(),
        getTimeline(7),
      ]);
      setStats(statsRes.data);
      setIncidents(incRes.data.incidents || []);
      setTimeline(timeRes.data.timeline || []);
    } catch (e) {
      setError('Could not connect to the API. Please try again.');
    } finally {
      setLoading(false);
    }
  }

  async function loadIncidents(status) {
    try {
      const res = await getRecentIncidents(status);
      setIncidents(res.data.incidents || []);
    } catch (e) {
      console.error(e);
    }
  }

  async function openIncident(id) {
    try {
      const res = await getIncidentById(id);
      setSelectedIncident(res.data);
    } catch (e) {
      console.error(e);
    }
  }

  function handleFilterChange(e) {
    const val = e.target.value;
    setStatusFilter(val);
    loadIncidents(val);
  }

  function getSevColor(sev) {
    if (sev >= 8) return '#e24b4a';
    if (sev >= 5) return '#e67e22';
    return '#27ae60';
  }

  const maxTimeline = Math.max(...timeline.map(t => t.count), 1);

  if (loading) return <div className="loading">Loading dashboard...</div>;

  return (
    <div>
      {error && <div className="alert-error">{error}</div>}

      {/* OVERVIEW STATS */}
      <div className="grid4" style={{ marginBottom: '1.5rem' }}>
        <div className="card">
          <div className="card-title">Total incidents</div>
          <div className="card-value">{stats?.total_incidents ?? '—'}</div>
        </div>
        <div className="card">
          <div className="card-title">Active</div>
          <div className="card-value" style={{ color: '#e24b4a' }}>
            {stats?.active ?? '—'}
          </div>
        </div>
        <div className="card">
          <div className="card-title">Dispatched</div>
          <div className="card-value" style={{ color: '#1a6fa8' }}>
            {stats?.dispatched ?? '—'}
          </div>
        </div>
        <div className="card">
          <div className="card-title">Resolved</div>
          <div className="card-value" style={{ color: '#1e8449' }}>
            {stats?.resolved ?? '—'}
          </div>
        </div>
      </div>

      {/* CHARTS ROW */}
      <div className="grid2" style={{ marginBottom: '1.5rem' }}>

        {/* BY CATEGORY */}
        <div className="card">
          <div className="section-title">By category</div>
          {stats?.by_category && Object.keys(stats.by_category).length > 0 ? (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {Object.entries(stats.by_category).map(([cat, count]) => {
                const colors = {
                  TRAUMA: '#e67e22',
                  FIRE: '#e24b4a',
                  THREAT: '#5b4abf',
                  MULTI: '#a93276',
                };
                const max = Math.max(...Object.values(stats.by_category), 1);
                return (
                  <div key={cat} style={{ display: 'flex', alignItems: 'center', gap: '10px', fontSize: '13px' }}>
                    <span style={{ width: '60px', color: '#888', textAlign: 'right' }}>{cat}</span>
                    <div style={{ flex: 1, height: '8px', background: '#eee', borderRadius: '4px', overflow: 'hidden' }}>
                      <div style={{
                        height: '100%',
                        width: `${(count / max) * 100}%`,
                        background: colors[cat] || '#888',
                        borderRadius: '4px',
                      }} />
                    </div>
                    <span style={{ fontWeight: '600', width: '20px' }}>{count}</span>
                  </div>
                );
              })}
            </div>
          ) : (
            <div className="empty">No category data yet</div>
          )}
          {stats?.avg_severity !== undefined && (
            <div style={{ marginTop: '1rem', fontSize: '13px', color: '#888', borderTop: '1px solid #f0f0f0', paddingTop: '1rem' }}>
              Average severity: <strong style={{ color: '#1a1a1a' }}>{stats.avg_severity} / 10</strong>
            </div>
          )}
        </div>

        {/* TIMELINE */}
        <div className="card">
          <div className="section-title">Last 7 days</div>
          {timeline.length > 0 ? (
            <>
              <div style={{ display: 'flex', alignItems: 'flex-end', gap: '6px', height: '100px' }}>
                {timeline.map(t => (
                  <div
                    key={t.date}
                    title={`${t.date}: ${t.count} incidents`}
                    style={{
                      flex: 1,
                      height: `${(t.count / maxTimeline) * 100}%`,
                      minHeight: '4px',
                      background: '#e24b4a',
                      borderRadius: '3px 3px 0 0',
                      opacity: 0.75,
                      cursor: 'default',
                      transition: 'opacity 0.2s',
                    }}
                    onMouseEnter={e => e.target.style.opacity = 1}
                    onMouseLeave={e => e.target.style.opacity = 0.75}
                  />
                ))}
              </div>
              <div style={{ display: 'flex', gap: '6px', marginTop: '6px' }}>
                {timeline.map(t => (
                  <div key={t.date} style={{ flex: 1, fontSize: '10px', color: '#aaa', textAlign: 'center' }}>
                    {t.date.slice(5)}
                  </div>
                ))}
              </div>
            </>
          ) : (
            <div className="empty">No timeline data yet</div>
          )}
        </div>
      </div>

      {/* INCIDENTS TABLE */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <div className="section-title" style={{ margin: 0 }}>Recent incidents</div>
          <div style={{ display: 'flex', gap: '8px', alignItems: 'center' }}>
            <select
              className="form-select"
              style={{ width: 'auto', fontSize: '13px', padding: '6px 10px' }}
              value={statusFilter}
              onChange={handleFilterChange}
            >
              <option value="">All statuses</option>
              <option value="ACTIVE">Active</option>
              <option value="DISPATCHED">Dispatched</option>
              <option value="RESOLVED">Resolved</option>
              <option value="CANCELLED">Cancelled</option>
            </select>
            <button className="btn-secondary" onClick={loadAll}>
              ↻ Refresh
            </button>
          </div>
        </div>

        {incidents.length === 0 ? (
          <div className="empty">No incidents found</div>
        ) : (
          <table className="table">
            <thead>
              <tr>
                <th>Summary</th>
                <th>Category</th>
                <th>Severity</th>
                <th>Status</th>
                <th>Bystander</th>
                <th>Time</th>
              </tr>
            </thead>
            <tbody>
              {incidents.map(inc => {
                const sev = inc.assessment?.severity_score || 0;
                const cat = inc.assessment?.category || 'UNKNOWN';
                const st = (inc.status || 'ACTIVE').toLowerCase();
                const time = inc.timestamp
                  ? new Date(inc.timestamp).toLocaleString()
                  : '—';
                return (
                  <tr key={inc._id} onClick={() => openIncident(inc._id)}>
                    <td style={{ maxWidth: '280px' }}>
                      <div style={{
                        whiteSpace: 'nowrap',
                        overflow: 'hidden',
                        textOverflow: 'ellipsis',
                        maxWidth: '280px',
                        fontSize: '13px',
                      }}>
                        {inc.report_summary || 'No summary'}
                      </div>
                    </td>
                    <td>
                      <span className={`badge badge-${cat.toLowerCase()}`}>{cat}</span>
                    </td>
                    <td>
                      <div style={{ display: 'flex', alignItems: 'center', gap: '6px' }}>
                        <div className="sev-bar">
                          <div
                            className="sev-fill"
                            style={{
                              width: `${sev * 10}%`,
                              background: getSevColor(sev),
                            }}
                          />
                        </div>
                        <span style={{ fontSize: '12px', color: '#888' }}>{sev}/10</span>
                      </div>
                    </td>
                    <td>
                      <span className={`badge badge-${st}`}>{inc.status}</span>
                    </td>
                    <td style={{ fontSize: '13px' }}>{inc.bystander?.name || '—'}</td>
                    <td style={{ fontSize: '12px', color: '#888' }}>{time}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        )}
      </div>

      {/* INCIDENT DETAIL DRAWER */}
      {selectedIncident && (
        <div className="card">
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
            <div className="section-title" style={{ margin: 0 }}>Incident detail</div>
            <button className="btn-secondary" onClick={() => setSelectedIncident(null)}>✕ Close</button>
          </div>

          <div className="grid2">
            <div>
              <table style={{ width: '100%', fontSize: '14px' }}>
                <tbody>
                  {[
                    ['Report ID', <span style={{ fontFamily: 'monospace', fontSize: '12px' }}>{selectedIncident._id}</span>],
                    ['Status', <span className={`badge badge-${(selectedIncident.status || '').toLowerCase()}`}>{selectedIncident.status}</span>],
                    ['Summary', selectedIncident.report_summary || '—'],
                    ['Bystander', `${selectedIncident.bystander?.name || '—'} · ${selectedIncident.bystander?.phone || '—'}`],
                    ['Location', selectedIncident.location?.address || '—'],
                    ['Coordinates', `${selectedIncident.location?.lat}, ${selectedIncident.location?.lng}`],
                    ['Category', selectedIncident.assessment?.category || '—'],
                    ['Severity', `${selectedIncident.assessment?.severity_score || '—'} / 10`],
                    ['Victims', selectedIncident.assessment?.victim_count || '—'],
                    ['Conscious', selectedIncident.assessment?.conscious === true ? 'Yes' : selectedIncident.assessment?.conscious === false ? 'No' : '—'],
                    ['Police escalation', selectedIncident.assessment?.escalation_police ? 'Yes' : 'No'],
                  ].map(([key, val]) => (
                    <tr key={key}>
                      <td style={{ color: '#888', padding: '7px 0', verticalAlign: 'top', paddingRight: '1rem' }}>{key}</td>
                      <td style={{ fontWeight: '500', padding: '7px 0' }}>{val}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>

            <div>
              <table style={{ width: '100%', fontSize: '14px' }}>
                <tbody>
                  {[
                    ['Services notified', selectedIncident.dispatch?.services_notified?.length ?? 0],
                    ['Services accepted', selectedIncident.dispatch?.services_accepted?.length ?? 0],
                    ['Services declined', selectedIncident.dispatch?.services_declined?.length ?? 0],
                    ['Services timed out', selectedIncident.dispatch?.services_timed_out?.length ?? 0],
                    ['Dispatch locked', selectedIncident.dispatch?.locked_categories?.length > 0 
                      ? selectedIncident.dispatch.locked_categories.join(', ') 
                      : 'No'],
                    ['Stress level', selectedIncident.memory?.bystander_stress_level || '—'],
                    ['Confused', selectedIncident.memory?.bystander_confused || '—'],
                    ['Last instruction', selectedIncident.memory?.last_instruction_given || '—'],
                    ['Chat turns', selectedIncident.chat_history?.length ?? 0],
                    ['Condition update', selectedIncident.memory?.victim_condition_update || '—'],
                  ].map(([key, val]) => (
                    <tr key={key}>
                      <td style={{ color: '#888', padding: '7px 0', verticalAlign: 'top', paddingRight: '1rem' }}>{key}</td>
                      <td style={{ fontWeight: '500', padding: '7px 0' }}>{val}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>

          {/* CHAT HISTORY */}
          {selectedIncident.chat_history?.length > 0 && (
            <div style={{ marginTop: '1.5rem' }}>
              <div className="section-title">Chat history</div>
              <div className="chat-area" style={{ maxHeight: '250px' }}>
                {selectedIncident.chat_history.map((msg, i) => (
                  <div key={i} className={`msg ${msg.role === 'user' ? 'msg-user' : 'msg-agent'}`}>
                    {msg.message}
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}