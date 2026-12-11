import React, { useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Menu } from 'lucide-react';
import SourceBoundary from './SourceBoundary';
import { useDataSource } from '../context/DataSourceContext';
import FloatingAssistant, { AssistantContext } from './FloatingAssistant';
import Sidebar from './Sidebar';
import GridBackdrop from './GridBackdrop';
import { api } from '../api/client';
import { PageShell } from './DesignSystem';

export default function Layout() {
  const { source, setSource, datasets, activeMeta } = useDataSource();
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantPrompt, setAssistantPrompt] = useState('');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [darkMode, setDarkMode] = useState(() => localStorage.getItem('energy-appearance') !== 'light');
  const [assistantStatus, setAssistantStatus] = useState(null);
  const location = useLocation();

  const openAssistant = (prompt = '') => {
    setAssistantPrompt(prompt);
    setAssistantOpen(true);
  };

  useEffect(() => {
    document.documentElement.classList.toggle('dark', darkMode);
    document.documentElement.classList.toggle('light', !darkMode);
    localStorage.setItem('energy-appearance', darkMode ? 'dark' : 'light');
  }, [darkMode]);

  useEffect(() => {
    api.getAssistantStatus().then(setAssistantStatus).catch(() => setAssistantStatus(null));
  }, []);

  useEffect(() => {
    setMobileMenuOpen(false);
    if (location.pathname === '/assistant') {
      setAssistantOpen(false);
    }
    if (new URLSearchParams(location.search).get('assistant') === 'open') {
      setAssistantOpen(true);
    }
  }, [location.pathname, location.search]);

  const selectedDataSource = source === 'none'
    ? 'synthetic campus microgrid'
    : activeMeta?.name || datasets.find(dataset => dataset.id === source)?.name || 'Uploaded data';
  const systemStatus = {
    ollamaAvailable: Boolean(assistantStatus?.providers?.ollama?.available),
    ollamaModel: assistantStatus?.providers?.ollama?.model,
    mcpAvailable: Boolean(assistantStatus?.mcp_server?.available),
    mcpToolCount: assistantStatus?.mcp_server?.available ? assistantStatus.mcp_server.tool_count : null,
    dataSource: selectedDataSource,
  };

  return (
    <AssistantContext.Provider value={openAssistant}>
      <GridBackdrop />
      <div className="app-shell">
        <Sidebar
          open={mobileMenuOpen}
          setOpen={setMobileMenuOpen}
          darkMode={darkMode}
          setDarkMode={setDarkMode}
          systemStatus={systemStatus}
          source={source}
          setSource={setSource}
          datasets={datasets}
        />
        <div className="app-content">
          <button
            type="button"
            className="mobile-menu-toggle"
            aria-label="Open navigation menu"
            aria-expanded={mobileMenuOpen}
            onClick={() => setMobileMenuOpen(true)}
          >
            <Menu size={20} />
          </button>
          <main>
            <PageShell>
              <SourceBoundary />
            </PageShell>
          </main>
        </div>
        <FloatingAssistant
          hidden={location.pathname === '/assistant' || location.pathname === '/'}
          open={assistantOpen}
          setOpen={setAssistantOpen}
          initialPrompt={assistantPrompt}
          setInitialPrompt={setAssistantPrompt}
        />
      </div>
    </AssistantContext.Provider>
  );
}
