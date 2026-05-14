import { useState, useEffect } from 'react';
import { getServiceAvailability, getServicePerformance } from '../api/index';

export default function Services() {
  const [availability, setAvailability] = useState([]);
  const [performance, setPerformance] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  useEffect(() => {
    loadAll();
  }, []);

  async function loadAll() {
    setLoading(true);
    setError('');
    try {
      const [availRes, perfRes] = await Promise.all([
        getServiceAvailability(),
        getServicePerformance(),
      ]);
      setAvailability(availRes.data.availability || []);
      setPerformance(perfRes.data.services || []);
    } catch (e) {
      setError('Could not connect to API at localhost:8000. Make sure the tracer API is running.');
    } finally {
      setLoading(false);
    }
  }

  const SEED_SERVICES = [
    { name: 'Nagpur Ambulance Central',  category: 'AMBULANCE', response_time: 8,  is_available: true  },
    { name: 'Mayo Hospital Ambulance',   category: 'AMBULANCE', response_time: 10, is_available: true  },
    { name: 'AIIMS Nagpur Ambulance',    category: 'AMBULANCE', response_time: 12, is_available: false },
    { name: 'Orange City Ambulance',     category: 'AMBULANCE', response_time: 7,  is_available: true  },
    { name: 'Nagpur Fire Station Central',category: 'FIRE',     response_time: 9,  is_available: true  },
    { name: 'Dharampeth Fire Station',   category: 'FIRE',      response_time: 11, is_available: true  },
    { name: 'Hingna Fire Station',       category: 'FIRE',      response_time: 18, is_available: true  },
    { name: 'Sitabuldi Police Station',  category: 'POLICE',    response_time: 6,  is_available: true  },
    { name: 'Dhantoli Police Station',   category: 'POLICE',    response_time: 8,  is_available: true  },
    { name: 'Pratap Nagar Police',       category: 'POLICE',    response_time: 14, is_available: false },
  ];

  function getCategoryColor(cat) {
    const colors = {
      AMBULANCE: '#e67e22',
      FIRE: '#e24b4a',
      POLICE: '#5b4abf',
    };
    return colors[cat] || '#888';
  }

  if (loading) return <div className="loading">Loading services...</div>;

  return (
    <div>
      {error && <div className="alert-error">{error}</div>}

      {/* AVAILABILITY SUMMARY CARDS */}
      <div className="grid3" style={{ marginBottom: '1.5rem' }}>
        {['AMBULANCE', 'FIRE', 'POLICE'].map(cat => {
          const row = availability.find(a => a.category === cat);
          const avail = parseInt(row?.available) || 0;
          const total = parseInt(row?.total) || 0;
          const icons = { AMBULANCE: '🚑', FIRE: '🚒', POLICE: '🚔' };
          return (
            <div className="card" key={cat}>
              <div className="card-title">
                {icons[cat]} {cat}
              </div>
              <div className="card-value" style={{ color: getCategoryColor(cat) }}>
                {row ? avail : '—'}
              </div>
              <div style={{ fontSize: '13px', color: '#888', marginTop: '4px' }}>
                of {row ? total : '—'} units available
              </div>

              {/* AVAILABILITY DOTS */}
              {row && (
                <div style={{ display: 'flex', gap: '6px', marginTop: '12px', flexWrap: 'wrap' }}>
                  {Array.from({ length: total }).map((_, i) => (
                    <div
                      key={i}
                      style={{
                        width: '10px',
                        height: '10px',
                        borderRadius: '50%',
                        background: i < avail ? getCategoryColor(cat) : '#eee',
                      }}
                    />
                  ))}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* ALL SERVICES TABLE */}
      <div className="card" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem' }}>
          <div className="section-title" style={{ margin: 0 }}>All services</div>
          <button className="btn-secondary" onClick={loadAll}>↻ Refresh</button>
        </div>

        <table className="table">
          <thead>
            <tr>
              <th>Name</th>
              <th>Category</th>
              <th>Avg response time</th>
              <th>Status</th>
            </tr>
          </thead>
          <tbody>
            {SEED_SERVICES.map((s, i) => (
              <tr key={i}>
                <td style={{ fontWeight: '500' }}>{s.name}</td>
                <td>
                  <span className={`badge badge-${s.category.toLowerCase()}`}>
                    {s.category}
                  </span>
                </td>
                <td style={{ fontSize: '13px' }}>{s.response_time} min</td>
                <td>
                  <span className={`badge ${s.is_available ? 'badge-resolved' : 'badge-active'}`}>
                    {s.is_available ? 'Available' : 'Unavailable'}
                  </span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      {/* PERFORMANCE TABLE — only shows if API is running */}
      {performance.length > 0 && (
        <div className="card">
          <div className="section-title">Service performance</div>
          <table className="table">
            <thead>
              <tr>
                <th>Name</th>
                <th>Category</th>
                <th>Total dispatches</th>
                <th>Accepted</th>
                <th>Declined</th>
                <th>Avg response (sec)</th>
                <th>Success rate</th>
              </tr>
            </thead>
            <tbody>
              {performance.map((s, i) => (
                <tr key={i}>
                  <td style={{ fontWeight: '500' }}>{s.name}</td>
                  <td>
                    <span className={`badge badge-${(s.category || '').toLowerCase()}`}>
                      {s.category}
                    </span>
                  </td>
                  <td>{s.total_dispatches ?? '—'}</td>
                  <td style={{ color: '#1e8449', fontWeight: '600' }}>
                    {s.accepted_count ?? '—'}
                  </td>
                  <td style={{ color: '#c0392b', fontWeight: '600' }}>
                    {s.declined_count ?? '—'}
                  </td>
                  <td>{s.avg_response_time_seconds
                    ? `${Math.round(s.avg_response_time_seconds)}s`
                    : '—'}
                  </td>
                  <td>
                    {s.success_rate != null
                      ? `${s.success_rate}%`
                      : '—'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}