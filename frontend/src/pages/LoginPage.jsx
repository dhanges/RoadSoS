import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { register, login, verifyOtp } from '../api/index';

export default function LoginPage({ setUser }) {
  const navigate = useNavigate();

  const [screen, setScreen] = useState('landing');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [success, setSuccess] = useState('');

  const [fullName, setFullName] = useState('');
  const [phone, setPhone] = useState('');
  const [otp, setOtp] = useState('');

  async function handleRegister() {
    if (!fullName.trim()) return setError('Please enter your name.');
    if (!phone.trim()) return setError('Please enter your phone number.');
    setError('');
    setLoading(true);
    try {
      await register(fullName, phone.replace(/\s/g, ''));
      setSuccess(`OTP sent to ${phone}`);
      setScreen('otp');
    } catch (e) {
      setError(e.response?.data?.detail || 'Registration failed.');
    } finally {
      setLoading(false);
    }
  }

  async function handleLogin() {
    if (!phone.trim()) return setError('Please enter your phone number.');
    setError('');
    setLoading(true);
    try {
      await login(phone.replace(/\s/g, ''));
      setSuccess(`OTP sent to ${phone}`);
      setScreen('otp');
    } catch (e) {
      setError(e.response?.data?.detail || 'Login failed. Try registering first.');
    } finally {
      setLoading(false);
    }
  }

  async function handleVerifyOtp() {
    if (!otp.trim()) return setError('Please enter the OTP.');
    setError('');
    setLoading(true);
    try {
      const res = await verifyOtp(phone.replace(/\s/g, ''), otp.trim());
      const user = res.data.user;
      setUser(user);
      if (user.is_admin) {
        navigate('/dashboard');
      } else {
        navigate('/');
      }
    } catch (e) {
      setError(e.response?.data?.detail || 'Invalid or expired OTP.');
    } finally {
      setLoading(false);
    }
  }

  return (
    <div style={{ minHeight: '80vh', display: 'flex', alignItems: 'center', justifyContent: 'center' }}>
      <div className="card" style={{ width: '100%', maxWidth: '420px' }}>

        <div style={{ textAlign: 'center', marginBottom: '2rem' }}>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px', marginBottom: '8px' }}>
            <div style={{ width: '12px', height: '12px', borderRadius: '50%', background: '#e24b4a', animation: 'pulse 1.8s infinite' }} />
            <span style={{ fontSize: '22px', fontWeight: '700', letterSpacing: '-0.5px' }}>RoadSOS</span>
          </div>
          <p style={{ fontSize: '13px', color: '#888' }}>Emergency coordination system</p>
        </div>

        {error && <div className="alert-error">{error}</div>}
        {success && <div className="alert-success">{success}</div>}

        {screen === 'landing' && (
          <div>
            <div className="form-group">
              <label className="form-label">Phone number</label>
              <input
                className="form-input"
                type="tel"
                placeholder="+919876543210"
                value={phone}
                onChange={e => setPhone(e.target.value)}
              />
              <div style={{ fontSize: '12px', color: '#aaa', marginTop: '4px' }}>
                E.164 format — include country code, no spaces
              </div>
            </div>
            <button className="btn-primary" onClick={handleLogin} disabled={loading} style={{ marginBottom: '10px' }}>
              {loading ? 'Sending OTP...' : 'Log in with OTP →'}
            </button>
            <div style={{ textAlign: 'center', fontSize: '13px', color: '#888', margin: '1rem 0' }}>— or —</div>
            <button className="btn-secondary" style={{ width: '100%' }} onClick={() => { setScreen('register'); setError(''); }}>
              New user? Register
            </button>
          </div>
        )}

        {screen === 'register' && (
          <div>
            <div className="form-group">
              <label className="form-label">Full name</label>
              <input
                className="form-input"
                type="text"
                placeholder="e.g. Priya Sharma"
                value={fullName}
                onChange={e => setFullName(e.target.value)}
              />
            </div>
            <div className="form-group">
              <label className="form-label">Phone number</label>
              <input
                className="form-input"
                type="tel"
                placeholder="+919876543210"
                value={phone}
                onChange={e => setPhone(e.target.value)}
              />
              <div style={{ fontSize: '12px', color: '#aaa', marginTop: '4px' }}>
                E.164 format — include country code, no spaces
              </div>
            </div>
            <button className="btn-primary" onClick={handleRegister} disabled={loading} style={{ marginBottom: '10px' }}>
              {loading ? 'Sending OTP...' : 'Register & send OTP →'}
            </button>
            <button className="btn-secondary" style={{ width: '100%' }} onClick={() => { setScreen('landing'); setError(''); }}>
              ← Back to login
            </button>
          </div>
        )}

        {screen === 'otp' && (
          <div>
            <p style={{ fontSize: '14px', color: '#555', marginBottom: '1.5rem', textAlign: 'center' }}>
              Enter the 6-digit code sent to<br />
              <strong>{phone}</strong>
            </p>
            <div className="form-group">
              <label className="form-label">OTP code</label>
              <input
                className="form-input"
                type="text"
                placeholder="123456"
                maxLength={6}
                value={otp}
                onChange={e => setOtp(e.target.value)}
                style={{ fontSize: '24px', letterSpacing: '8px', textAlign: 'center' }}
              />
            </div>
            <button className="btn-primary" onClick={handleVerifyOtp} disabled={loading} style={{ marginBottom: '10px' }}>
              {loading ? 'Verifying...' : 'Verify OTP →'}
            </button>
            <button className="btn-secondary" style={{ width: '100%' }} onClick={() => { setScreen('landing'); setError(''); setSuccess(''); setOtp(''); }}>
              ← Start over
            </button>
          </div>
        )}

      </div>
    </div>
  );
}