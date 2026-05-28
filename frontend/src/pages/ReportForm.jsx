import { useState, useEffect } from 'react';
import { useNavigate } from 'react-router-dom';
import { createReport, getMe } from '../api/index';

const TRIAGE_QUESTIONS = [
  {
    key: 'category',
    question: 'What kind of emergency is this?',
    options: [
      { label: '🚗 Road accident / trauma', value: 'TRAUMA' },
      { label: '🔥 Fire', value: 'FIRE' },
      { label: '⚠️ Threat / violence', value: 'THREAT' },
      { label: '🚨 Multiple emergencies', value: 'MULTI' },
    ],
  },
  {
    key: 'victims',
    question: 'How many victims are there?',
    options: [
      { label: '1', value: '1' },
      { label: '2–3', value: '2-3' },
      { label: '4 or more', value: '4+' },
    ],
  },
  {
    key: 'conscious',
    question: 'Is the victim conscious?',
    options: [
      { label: 'Yes', value: 'yes' },
      { label: 'No / unsure', value: 'no' },
    ],
  },
  {
    key: 'bleeding',
    question: 'Is there visible bleeding?',
    options: [
      { label: 'Yes', value: 'yes' },
      { label: 'No', value: 'no' },
    ],
  },
  {
    key: 'breathing',
    question: 'Is the victim breathing?',
    options: [
      { label: 'Yes', value: 'yes' },
      { label: 'No / unsure', value: 'no' },
    ],
  },
  {
    key: 'needs_towing',
    question: 'Does the vehicle need to be towed?',
    onlyFor: 'TRAUMA',
    options: [
      { label: 'Yes', value: 'yes' },
      { label: 'No', value: 'no' },
    ],
  },
];

export default function ReportForm() {
  const navigate = useNavigate();

  const [step, setStep] = useState(1);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const [bystander, setBystander] = useState({ name: '', phone: '' });
  // Pre-fill from session on load
  useEffect(() => {
    getMe()
    .then(res => setBystander({ name: res.data.name, phone: res.data.phone }))
    .catch(() => {});
  }, []);

  const [location, setLocation] = useState({ lat: '', lng: '', address: '' });
  const [answers, setAnswers] = useState({});
  const [image, setImage] = useState(null);

  function selectAnswer(key, value) {
    setAnswers(prev => ({ ...prev, [key]: value }));
  }

  function getLocation() {
    if (!navigator.geolocation) return;
    navigator.geolocation.getCurrentPosition(pos => {
      setLocation(prev => ({
        ...prev,
        lat: pos.coords.latitude.toFixed(4),
        lng: pos.coords.longitude.toFixed(4),
      }));
    });
  }

  function validateStep1() {
    if (!bystander.name.trim()) return 'Please enter your name.';
    if (!bystander.phone.trim()) return 'Please enter your phone number.';
    if (!location.address.trim()) return 'Please enter the location / address.';
    return '';
  }

  function validateStep2() {
    for (const q of TRIAGE_QUESTIONS) {
      if (q.onlyFor && answers.category !== q.onlyFor) continue;
      if (!answers[q.key]) return `Please answer: "${q.question}"`;
    }
    return '';
  }

  function goToStep2() {
    const err = validateStep1();
    if (err) { setError(err); return; }
    setError('');
    setStep(2);
  }

  async function submitReport() {
    const err = validateStep2();
    if (err) { setError(err); return; }
    setError('');
    setLoading(true);

    const reportData = {
      bystander: {
        name: bystander.name,
        phone: bystander.phone,
      },
      location: {
        lat: parseFloat(location.lat) || 21.1458,
        lng: parseFloat(location.lng) || 79.0882,
        address: location.address,
      },
      answers,
    };

    try {
      const res = await createReport(reportData);
      const reportId = res.data.report_id;

      if (image) {
        const formData = new FormData();
        formData.append('file', image);
        formData.append('report_id', reportId);
        await fetch(`${process.env.REACT_APP_API_URL || 'http://localhost:8000'}/api/report/image`, {
          method: 'POST',
          body: formData,
        });
      }
      navigate(`/chat/${reportId}`);
    } catch (e) {
      setError('Could not submit report. Is the API running?');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <div className="steps">
        <div className={`step ${step === 1 ? 'active' : 'done'}`}>
          <div className="step-num">{step > 1 ? '✓' : '1'}</div>
          <span>Your details</span>
        </div>
        <div className="step-line" />
        <div className={`step ${step === 2 ? 'active' : step > 2 ? 'done' : ''}`}>
          <div className="step-num">2</div>
          <span>Triage questions</span>
        </div>
        <div className="step-line" />
        <div className="step">
          <div className="step-num">3</div>
          <span>First aid guidance</span>
        </div>
      </div>

      {error && <div className="alert-error">{error}</div>}

      {step === 1 && (
        <div className="grid2" style={{ alignItems: 'start' }}>
          <div className="card">
            <div className="section-title">Your information</div>

            <div className="form-group">
              <label className="form-label">Your name</label>
              <input
                className="form-input"
                type="text"
                placeholder="e.g. Priya Sharma"
                value={bystander.name}
                onChange={e => setBystander(prev => ({ ...prev, name: e.target.value }))}
              />
            </div>

            <div className="form-group">
              <label className="form-label">Phone number</label>
              <input
                className="form-input"
                type="tel"
                placeholder="+91 98765 43210"
                value={bystander.phone}
                onChange={e => setBystander(prev => ({ ...prev, phone: e.target.value }))}
              />
            </div>
          </div>

          <div className="card">
            <div className="section-title">Location</div>

            <div className="form-group">
              <label className="form-label">Address / landmark</label>
              <input
                className="form-input"
                type="text"
                placeholder="e.g. Sitabuldi, Nagpur"
                value={location.address}
                onChange={e => setLocation(prev => ({ ...prev, address: e.target.value }))}
              />
            </div>

            <div className="grid2" style={{ gap: '8px' }}>
              <div className="form-group">
                <label className="form-label">Latitude</label>
                <input
                  className="form-input"
                  type="number"
                  placeholder="21.1458"
                  value={location.lat}
                  onChange={e => setLocation(prev => ({ ...prev, lat: e.target.value }))}
                />
              </div>
              <div className="form-group">
                <label className="form-label">Longitude</label>
                <input
                  className="form-input"
                  type="number"
                  placeholder="79.0882"
                  value={location.lng}
                  onChange={e => setLocation(prev => ({ ...prev, lng: e.target.value }))}
                />
              </div>
            </div>

            <button className="btn-secondary" style={{ width: '100%' }} onClick={getLocation}>
              📍 Use my current location
            </button>

            <button
              className="btn-primary"
              style={{ marginTop: '1rem' }}
              onClick={goToStep2}
            >
              Next →
            </button>
          </div>
        </div>
      )}

      {step === 2 && (
        <div className="card" style={{ maxWidth: '680px', margin: '0 auto' }}>
          <div className="section-title">Triage questions</div>
          <p style={{ fontSize: '14px', color: '#666', marginBottom: '1.5rem' }}>
            Answer quickly — this helps us dispatch the right services immediately.
          </p>

          {TRIAGE_QUESTIONS.filter(q => !q.onlyFor || answers.category === q.onlyFor).map(q => (
            <div key={q.key} style={{ marginBottom: '1.5rem' }}>
              <div style={{ fontSize: '14px', fontWeight: '500', marginBottom: '8px' }}>
                {q.question}
              </div>
              <div className="option-group">
                {q.options.map(opt => (
                  <button
                    key={opt.value}
                    className={`option-btn ${answers[q.key] === opt.value ? 'selected' : ''}`}
                    onClick={() => selectAnswer(q.key, opt.value)}
                  >
                    {opt.label}
                  </button>
                ))}
              </div>
            </div>
          ))}
        <div className="form-group" style={{ marginTop: '1rem' }}>
          <label className="form-label">📷 Photo of the scene (optional)</label>
          <input
            type="file"
            accept="image/*"
            className="form-input"
            onChange={e => setImage(e.target.files[0])}
          />
        </div>
          <div style={{ display: 'flex', gap: '1rem', marginTop: '1rem' }}>
            <button className="btn-secondary" onClick={() => { setStep(1); setError(''); }}>
              ← Back
            </button>
            <button
              className="btn-primary"
              onClick={submitReport}
              disabled={loading}
            >
              {loading ? 'Submitting...' : '🚨 Submit emergency report'}
            </button>
          </div>
        </div>
      )}
    </div>
  );
}