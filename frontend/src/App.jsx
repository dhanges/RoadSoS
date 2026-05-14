import { BrowserRouter, Routes, Route, NavLink } from 'react-router-dom';
import ReportForm from './pages/ReportForm';
import ChatPage from './pages/ChatPage';
import Dashboard from './pages/Dashboard';
import Services from './pages/Services';
import './App.css';

function App() {
  return (
    <BrowserRouter>
      <div className="app">
        <nav className="navbar">
          <div className="brand">
            <span className="brand-dot"></span>
            <span className="brand-name">RoadSOS</span>
          </div>
          <div className="nav-links">
            <NavLink to="/" end className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}>
              Report Emergency
            </NavLink>
            <NavLink to="/dashboard" className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}>
              Dashboard
            </NavLink>
            <NavLink to="/services" className={({isActive}) => isActive ? 'nav-link active' : 'nav-link'}>
              Services
            </NavLink>
          </div>
        </nav>

        <main className="main-content">
          <Routes>
            <Route path="/" element={<ReportForm />} />
            <Route path="/chat/:reportId" element={<ChatPage />} />
            <Route path="/dashboard" element={<Dashboard />} />
            <Route path="/services" element={<Services />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  );
}

export default App;
