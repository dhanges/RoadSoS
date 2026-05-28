import { BrowserRouter, Routes, Route, NavLink, Navigate, useNavigate } from 'react-router-dom';
import { useState, useEffect } from 'react';
import { getMe, logout as apiLogout } from './api/index';
import ReportForm from './pages/ReportForm';
import ChatPage from './pages/ChatPage';
import Dashboard from './pages/Dashboard';
import Services from './pages/Services';
import LoginPage from './pages/LoginPage';
import ResponderPage from './pages/ResponderPage';
import './App.css';


// ─── Protected route: redirects to /login if no user ─────────────
function ProtectedRoute({ user, adminOnly, children }) {
  if (!user) return <Navigate to="/login" replace />;
  if (adminOnly && !user.is_admin) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  const [user, setUser] = useState(undefined); // undefined = still loading

  // On app load, check if we already have a session cookie
  useEffect(() => {
    getMe()
      .then(res => setUser(res.data))
      .catch(() => setUser(null)); // no session = null
  }, []);

  async function handleLogout() {
    await apiLogout();
    setUser(null);
  }

  // Still checking session — show nothing to avoid flash
  if (user === undefined) return null;

  return (
    <BrowserRouter>
      <div className="app">
        <nav className="navbar">
          <div className="brand">
            <span className="brand-dot"></span>
            <span className="brand-name">RoadSOS</span>
          </div>
          <div className="nav-links">
            {/* Always visible */}
            <NavLink to="/" end className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}>
              Report Emergency
            </NavLink>
            {/* Only show dashboard + services to admins */}
            {user?.is_admin && (
              <>
                <NavLink to="/dashboard" className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}>
                  Dashboard
                </NavLink>
                <NavLink to="/services" className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}>
                  Services
                </NavLink>
              </>
            )}
            {/* Auth button */}
            {user ? (
              <button
                className="btn-secondary"
                onClick={handleLogout}
                style={{ fontSize: '13px', padding: '6px 14px' }}
              >
                Log out · {user.name?.split(' ')[0]}
              </button>
            ) : (
              <NavLink to="/login" className={({ isActive }) => isActive ? 'nav-link active' : 'nav-link'}>
                Log in
              </NavLink>
            )}
          </div>
        </nav>

        <main className="main-content">
          <Routes>
            {/* Public routes */}
            <Route path="/login" element={<LoginPage setUser={setUser} />} />
            <Route path="/" element={
              <ProtectedRoute user={user}>
                <ReportForm />
              </ProtectedRoute>
            } />
            <Route path="/chat/:reportId" element={<ChatPage />} />
            <Route path="/respond/:token" element={<ResponderPage />} />

            {/* Admin-only routes */}
            <Route path="/dashboard" element={
              <ProtectedRoute user={user} adminOnly>
                <Dashboard />
              </ProtectedRoute>
            } />
            <Route path="/services" element={
              <ProtectedRoute user={user} adminOnly>
                <Services />
              </ProtectedRoute>
            } />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}