import { useState, useEffect, useRef } from 'react';
import { useParams } from 'react-router-dom';
import { getIncidentById } from '../api/index';

export default function ChatPage() {
  const { reportId } = useParams();
  const [report, setReport] = useState(null);
  const [messages, setMessages] = useState([
    {
      role: 'assistant',
      message: 'Hello! I am here to guide you through this. Stay calm — help is on the way. Can you tell me the current condition of the victim?',
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [loadingReport, setLoadingReport] = useState(true);
  const bottomRef = useRef(null);

  useEffect(() => {
    async function fetchReport() {
      try {
        const res = await getIncidentById(reportId);
        setReport(res.data);
      } catch (e) {
        console.error('Could not load report:', e);
      } finally {
        setLoadingReport(false);
      }
    }
    fetchReport();
    const interval = setInterval(fetchReport, 5000);
    return () => clearInterval(interval);
  }, [reportId]);
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages]);

  async function sendMessage() {
    const text = input.trim();
    if (!text || loading) return;
    setInput('');

    const userMsg = { role: 'user', message: text };
    setMessages(prev => [...prev, userMsg]);
    setLoading(true);

    try {
      const res = await fetch('http://localhost:8000/api/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ report_id: reportId, message: text }),
      });
      const data = await res.json();
      setMessages(prev => [...prev, { role: 'assistant', message: data.response }]);
    } catch (e) {
      setMessages(prev => [
        ...prev,
        {
          role: 'assistant',
          message: 'Keep the victim still and calm. Monitor their breathing. Help is on the way.',
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function handleKey(e) {
    if (e.key === 'Enter') sendMessage();
  }

  if (loadingReport) return <div className="loading">Loading report...</div>;

  const category = report?.assessment?.category || 'TRAUMA';
  const severity = report?.assessment?.severity_score || '—';
  const bystanderName = report?.bystander?.name || 'Bystander';
  const address = report?.location?.address || '—';

  return (
    <div className="grid2" style={{ alignItems: 'start' }}>

      {/* LEFT — report info + dispatch status */}
      <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>

        <div className="alert-success">
          ✅ Report submitted successfully! Help has been dispatched.
        </div>

        <div className="card">
          <div className="section-title">Report summary</div>
          <table style={{ width: '100%', fontSize: '14px' }}>
            <tbody>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Report ID</td>
                <td style={{ fontFamily: 'monospace', fontSize: '12px' }}>{reportId}</td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Bystander</td>
                <td>{bystanderName}</td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Location</td>
                <td>{address}</td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Category</td>
                <td>
                  <span className={`badge badge-${category.toLowerCase()}`}>
                    {category}
                  </span>
                </td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Severity</td>
                <td>
                  <div className="sev-bar">
                    <div
                      className="sev-fill"
                      style={{
                        width: `${(severity / 10) * 100}%`,
                        background: severity >= 8 ? '#e24b4a' : severity >= 5 ? '#e67e22' : '#27ae60',
                      }}
                    />
                  </div>
                  {severity} / 10
                </td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Victims</td>
                <td>{report?.assessment?.victim_count || '—'}</td>
              </tr>
              <tr>
                <td style={{ color: '#888', padding: '6px 0' }}>Conscious</td>
                <td>
                  {report?.assessment?.conscious === true
                    ? 'Yes'
                    : report?.assessment?.conscious === false
                    ? 'No'
                    : '—'}
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div className="card">
          <div className="section-title">Dispatch status</div>
          <div style={{ fontSize: '14px', display: 'flex', flexDirection: 'column', gap: '10px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#888' }}>Services notified</span>
              <span style={{ fontWeight: '600' }}>
                {report?.dispatch?.services_notified?.length ?? 0}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#888' }}>Services accepted</span>
              <span style={{ fontWeight: '600', color: '#1e8449' }}>
                {report?.dispatch?.services_accepted?.length ?? 0}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#888' }}>Services declined</span>
              <span style={{ fontWeight: '600', color: '#c0392b' }}>
                {report?.dispatch?.services_declined?.length ?? 0}
              </span>
            </div>
            <div style={{ display: 'flex', justifyContent: 'space-between' }}>
              <span style={{ color: '#888' }}>Dispatch locked</span>
              <span style={{ fontWeight: '600' }}>
                {report?.dispatch?.locked ? 'Yes' : 'No'}
              </span>
            </div>
          </div>
        </div>

      </div>

      {/* RIGHT — first aid chat */}
      <div className="card">
        <div className="section-title">🩺 First aid guidance</div>
        <p style={{ fontSize: '13px', color: '#888', marginBottom: '1rem' }}>
          Chat with the first aid agent while you wait for help to arrive.
        </p>

        <div className="chat-area">
          {messages.map((msg, i) => (
            <div key={i} className={`msg ${msg.role === 'user' ? 'msg-user' : 'msg-agent'}`}>
              {msg.message}
            </div>
          ))}
          {loading && (
            <div className="msg msg-agent" style={{ color: '#888' }}>
              Typing...
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        <div className="chat-input-row">
          <input
            className="chat-input"
            type="text"
            placeholder="Type your message..."
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKey}
            disabled={loading}
          />
          <button className="chat-send" onClick={sendMessage} disabled={loading}>
            Send
          </button>
        </div>
      </div>

    </div>
  );
}