import React, { Suspense, useEffect, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { Menu } from 'lucide-react';
import SourceBoundary from './SourceBoundary';
import { useDataSource } from '../context/DataSourceContext';
import FloatingAssistant, { AssistantContext } from './FloatingAssistant';
import Sidebar from './Sidebar';
import GridBackdrop from './GridBackdrop';
import { api } from '../api/client';
import { PageShell } from './DesignSystem';
import LoadingState from './LoadingState';
import TourProvider, { useTour } from './tour/TourProvider';
import { OverviewModeContext } from './overview/OverviewModeContext';

function AppTopBar({ onOpenMenu, menuOpen }) {
  const { startTour } = useTour();
  return (
    <header className="app-topbar">
      <button
        type="button"
        className="mobile-menu-toggle"
        aria-label="Open navigation menu"
        aria-expanded={menuOpen}
        onClick={onOpenMenu}
      >
        <Menu size={20} />
      </button>
      <button type="button" className="demo-tour-launcher" onClick={startTour}>
        Demo <kbd>D</kbd>
      </button>
    </header>
  );
}

export default function Layout() {
  const { source, setSource, datasets, activeMeta } = useDataSource();
  const [assistantOpen, setAssistantOpen] = useState(false);
  const [assistantPrompt, setAssistantPrompt] = useState('');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [assistantStatus, setAssistantStatus] = useState(null);
  const [cinematic, setCinematic] = useState(false);
  const location = useLocation();

  const openAssistant = (prompt = '') => {
    setAssistantPrompt(prompt);
    setAssistantOpen(true);
  };

  useEffect(() => {
    document.documentElement.classList.add('dark');
    document.documentElement.classList.remove('light');
  }, []);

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
      <TourProvider>
        <GridBackdrop />
        <OverviewModeContext.Provider value={{ cinematic, setCinematic }}>
          <div className={`app-shell${cinematic ? ' is-overview-cinematic' : ''}`}>
          <Sidebar
            open={mobileMenuOpen}
            setOpen={setMobileMenuOpen}
            systemStatus={systemStatus}
            source={source}
            setSource={setSource}
            datasets={datasets}
          />
          <div className="app-content">
            <AppTopBar onOpenMenu={() => setMobileMenuOpen(true)} menuOpen={mobileMenuOpen} />
            <main>
              <PageShell>
                <Suspense fallback={<LoadingState />}>
                  <SourceBoundary />
                </Suspense>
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
        </OverviewModeContext.Provider>
      </TourProvider>
    </AssistantContext.Provider>
  );
}
