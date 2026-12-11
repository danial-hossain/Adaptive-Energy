import React from 'react';
import { NavLink, useLocation } from 'react-router-dom';
import {
  Activity,
  BatteryCharging,
  BookOpen,
  Bot,
  FileText,
  GitCompare,
  LayoutDashboard,
  Moon,
  ShieldAlert,
  Sliders,
  Sun,
  TrendingUp,
  UploadCloud,
  X,
  Zap,
} from 'lucide-react';

const navigationGroups = [
  {
    title: 'Monitor',
    items: [
      { name: 'Dashboard', path: '/', icon: LayoutDashboard },
      { name: 'Energy use', path: '/energy', icon: Activity },
      { name: 'My Energy Data', path: '/data', icon: UploadCloud },
    ],
  },
  {
    title: 'Optimize',
    items: [
      { name: 'Forecast', path: '/forecasting', icon: TrendingUp },
      { name: 'Battery storage', path: '/battery', icon: BatteryCharging },
      { name: 'Smart control', path: '/adaptive', icon: Sliders },
      { name: 'Compare strategies', path: '/comparison', icon: GitCompare },
      { name: 'Risk (CVaR · DRO)', path: '/risk', icon: ShieldAlert },
    ],
  },
  {
    title: 'Assist',
    items: [
      { name: 'AI Agent', path: '/assistant', icon: Bot },
      { name: 'Study & methods', path: '/research', icon: BookOpen },
      { name: 'Docs', path: '/docs', icon: FileText },
      { name: 'About the project', path: '/about', icon: FileText },
    ],
  },
];

export default function Sidebar({
  open,
  setOpen,
  darkMode,
  setDarkMode,
  systemStatus,
  source,
  setSource,
  datasets,
}) {
  const location = useLocation();
  const readyDatasets = datasets.filter(dataset => dataset.status === 'ready');

  return (
    <>
      {open && <button className="mobile-nav-backdrop" aria-label="Close navigation menu" onClick={() => setOpen(false)} />}
      <aside className={`app-sidebar ${open ? 'is-open' : ''}`} aria-label="Main navigation">
        <div className="sidebar-brand">
          <NavLink to="/" className="brand-link" aria-label="Adaptive Energy Brain home" onClick={() => setOpen(false)}>
            <span className="brand-icon"><Zap size={19} aria-hidden="true" /></span>
            <span className="brand-name">Adaptive Energy<br />Brain</span>
          </NavLink>
          <button type="button" className="mobile-nav-close" aria-label="Close navigation menu" onClick={() => setOpen(false)}>
            <X size={18} />
          </button>
        </div>

        <nav className="sidebar-navigation">
          {navigationGroups.map(group => (
            <section className="sidebar-group" key={group.title} aria-label={group.title}>
              <h2>{group.title}</h2>
              {group.items.map(item => (
                <NavLink
                  key={item.path}
                  to={item.path}
                  end={item.path === '/'}
                  onClick={() => setOpen(false)}
                  className={({ isActive }) => `sidebar-link${isActive ? ' active' : ''}`}
                  aria-current={location.pathname === item.path ? 'page' : undefined}
                >
                  <item.icon size={16} aria-hidden="true" />
                  <span>{item.name}</span>
                </NavLink>
              ))}
            </section>
          ))}
        </nav>

        <div className="sidebar-footer">
          <section className="system-status" aria-label="System status">
            <strong className="system-status-title">System status</strong>
            <div className="system-status-row" title={`Ollama: ${systemStatus?.ollamaAvailable ? 'available' : 'unavailable'} · ${systemStatus?.ollamaModel || 'model not configured'}`}>
              <span className={`system-status-dot ${systemStatus?.ollamaAvailable ? 'is-online' : 'is-warning'}`} aria-hidden="true" />
              <span>{systemStatus?.ollamaAvailable ? `Local ${systemStatus.ollamaModel} · Ollama online` : 'Local Ollama offline'}</span>
            </div>
            <div className="system-status-row" title={`MCP server: ${systemStatus?.mcpToolCount ?? 'unavailable'} tools`}>
              <span className={`system-status-dot ${systemStatus?.mcpAvailable ? 'is-online' : 'is-warning'}`} aria-hidden="true" />
              <span>{systemStatus?.mcpAvailable ? `MCP server · ${systemStatus.mcpToolCount} tools` : 'MCP server · unavailable'}</span>
            </div>
            <label className="system-status-source">
              <span className="system-status-dot is-online" aria-hidden="true" />
              <span>Data: {systemStatus?.dataSource || 'unavailable'}</span>
              <select aria-label="Active data source" value={source} onChange={event => setSource(event.target.value)}>
                <option value="none">Published synthetic study</option>
                <option value="opsd-DE">OPSD Germany · country-level</option>
                <option value="noaa-Dhaka">NOAA Dhaka · weather station</option>
                <option value="nsrdb-Dhaka">NSRDB from NLR · Dhaka irradiance</option>
                {readyDatasets.map(dataset => <option key={dataset.id} value={dataset.id}>{dataset.name}</option>)}
              </select>
            </label>
          </section>
          <button
            type="button"
            className="theme-toggle"
            onClick={() => setDarkMode(!darkMode)}
            aria-label={darkMode ? 'Switch to light theme' : 'Switch to dark theme'}
          >
            {darkMode ? <Sun size={15} aria-hidden="true" /> : <Moon size={15} aria-hidden="true" />}
            <span>{darkMode ? 'Light theme' : 'Dark theme'}</span>
          </button>
        </div>
      </aside>
    </>
  );
}
