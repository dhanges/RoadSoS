import { useState, useEffect } from 'react';
import { useParams } from 'react-router-dom';
import axios from 'axios';

const API = process.env.REACT_APP_API_URL || 'http://localhost:8000';

const CATEGORY_COLORS = {
  TRAUMA: '#e67e22',
  FIRE: '#e24b4a',
  THREAT: '#5b4abf',
  MULTI: '#a93276',
};

export default function ResponderPage() {
  const { token } = useParams();

  const [state, setState] = useState('loading'); // loading | ready | accepted | declined | error
  const [report, setReport] = useState(null);
  const [service, setService] = useState(null);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  // On load — verify token and fetch incident details
  useEffect(() => {
    axios.get(`${API}/api/responder/verify/${token}`)
      .then(res => {
        setReport(res.data.report);
        setService(res.data.service);
        setState('ready');
      })
      .catch(e => {
        setError(e.response?.data?.detail || 'Invalid or expired dispatch link.');
        setState('error');
      });
  }, [token]);

  async function handleAccept() {
    setLoading(true);
    try {
      await axios.post(
        `${API}/api/responder/accept/${report.id}/${service.id}`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setState('accepted');
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to accept dispatch.');
    } finally {
      setLoading(false);
    }
  }

  async function handleDecline() {
    setLoading(true);
    try {
      await axios.post(
        `${API}/api/responder/decline/${report.id}/${service.id}`,
        {},
        { headers: { Authorization: `Bearer ${token}` } }
      );
      setState('declined');
    } catch (e) {
      setError(e.response?.data?.detail || 'Failed to update status.');
    } finally {
      setLoading(false);
    }
  }

  function getSevColor(sev) {
    if (sev >= 8) return '#e24b4a';
    if (sev >= 5) return '#e67e22';
    return '#27ae60';
  }

  // ── LOADING ──
  if (state === 'loading') {
    return <div className="loading">Verifying dispatch link...</div>;
  }

  // ── ERROR ──
  if (state === 'error') {
    return (
      <div style={{ maxWidth: '480px', margin: '4rem auto' }}>
        <div className="alert-error">{error}</div>
        <div style={{ fontSize: '13px', color: '#888', textAlign: 'center', marginTop: '1rem' }}>
          This link may have expired or already been actioned.
        </div>
      </div>
    );
  }

  // ── ACCEPTED ──
  if (state === 'accepted') {
    return (
      <div style={{ maxWidth: '480px', margin: '4rem auto' }}>
        <div className="card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '48px', marginBottom: '1rem' }}>✅</div>
          <div style={{ fontSize: '20px', fontWeight: '700', marginBottom: '0.5rem' }}>Dispatch Accepted</div>
          <p style={{ color: '#555', fontSize: '14px', marginBottom: '1.5rem' }}>
            The bystander has been notified you are en route.
          </p>
          <div className="card" style={{ background: '#f9f9f9', textAlign: 'left' }}>
            <div style={{ fontSize: '13px', color: '#888', marginBottom: '4px' }}>Bystander contact</div>
            <div style={{ fontWeight: '600' }}>{report.bystander_name}</div>
            <div style={{ fontSize: '14px', color: '#555' }}>{report.bystander_phone}</div>
          </div>
          <div style={{ marginTop: '1rem', fontSize: '13px', color: '#888' }}>
            📍 {report.address}
          </div>
        </div>
      </div>
    );
  }

  // ── DECLINED ──
  if (state === 'declined') {
    return (
      <div style={{ maxWidth: '480px', margin: '4rem auto' }}>
        <div className="card" style={{ textAlign: 'center' }}>
          <div style={{ fontSize: '48px', marginBottom: '1rem' }}>⛔</div>
          <div style={{ fontSize: '20px', fontWeight: '700', marginBottom: '0.5rem' }}>Marked Unavailable</div>
          <p style={{ color: '#555', fontSize: '14px' }}>
            The next available service will be contacted.
          </p>
        </div>
      </div>
    );
  }

  // ── READY: show incident + action buttons ──
  const catColor = CATEGORY_COLORS[report.category] || '#888';

  return (
    <div style={{ maxWidth: '520px', margin: '2rem auto' }}>

      {/* HEADER */}
      <div className="card" style={{ marginBottom: '1rem', borderLeft: `4px solid ${catColor}` }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'flex-start', marginBottom: '1rem' }}>
          <div>
            <div style={{ fontSize: '12px', color: '#888', marginBottom: '4px' }}>
              Dispatch request for {service.name}
            </div>
            <span className={`badge badge-${report.category.toLowerCase()}`}>
              {report.category}
            </span>
          </div>
          <div style={{ textAlign: 'right' }}>
            <div style={{ fontSize: '12px', color: '#888' }}>Severity</div>
            <div style={{ fontSize: '28px', fontWeight: '700', color: getSevColor(report.severity_score) }}>
              {report.severity_score}/10
            </div>
          </div>
        </div>

        <p style={{ fontSize: '14px', color: '#333', lineHeight: '1.6', marginBottom: '1rem' }}>
          {report.summary}
        </p>

        <table style={{ width: '100%', fontSize: '13px' }}>
          <tbody>
            {[
              ['📍 Location', report.address],
              ['👥 Victims', report.victim_count],
              ['📞 Bystander', `${report.bystander_name} · ${report.bystander_phone}`],
            ].map(([key, val]) => (
              <tr key={key}>
                <td style={{ color: '#888', padding: '5px 0', paddingRight: '1rem', whiteSpace: 'nowrap' }}>{key}</td>
                <td style={{ fontWeight: '500', padding: '5px 0' }}>{val}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {error && <div className="alert-error" style={{ marginBottom: '1rem' }}>{error}</div>}

      {/* ACTION BUTTONS */}
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '1rem' }}>
        <button
          onClick={handleAccept}
          disabled={loading}
          style={{
            padding: '16px',
            background: '#1e8449',
            color: 'white',
            border: 'none',
            borderRadius: '10px',
            fontSize: '16px',
            fontWeight: '700',
            cursor: 'pointer',
            opacity: loading ? 0.6 : 1,
          }}
        >
          ✅ Accept
        </button>
        <button
          onClick={handleDecline}
          disabled={loading}
          style={{
            padding: '16px',
            background: '#f5f5f5',
            color: '#555',
            border: '1px solid #ddd',
            borderRadius: '10px',
            fontSize: '16px',
            fontWeight: '600',
            cursor: 'pointer',
            opacity: loading ? 0.6 : 1,
          }}
        >
          ⛔ Unavailable
        </button>
      </div>

      <div style={{ textAlign: 'center', fontSize: '12px', color: '#aaa', marginTop: '1rem' }}>
        This link expires in 2 hours and is single-use.
      </div>
    </div>
  );
}