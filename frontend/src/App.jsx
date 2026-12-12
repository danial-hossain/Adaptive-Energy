import React, { lazy, useEffect } from 'react';
import { DataSourceProvider } from './context/DataSourceContext';
import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import Layout from './components/Layout';

const routeLoaders = {
  overview: () => import('./pages/OverviewDashboard'),
  data: () => import('./pages/MyEnergyData'),
  energy: () => import('./pages/EnergyMonitoring'),
  forecasting: () => import('./pages/ForecastingPage'),
  battery: () => import('./pages/BatteryManagement'),
  comparison: () => import('./pages/ControllerComparison'),
  risk: () => import('./pages/RiskAnalytics'),
  adaptive: () => import('./pages/AdaptiveControl'),
  assistant: () => import('./pages/AIAssistant'),
  explorer: () => import('./pages/SimulationExplorer'),
  research: () => import('./pages/ResearchResults'),
  docs: () => import('./pages/DocsPage'),
  about: () => import('./pages/AboutPage'),
  overviewStory: () => import('./pages/OverviewStory'),
};

const OverviewDashboard = lazy(routeLoaders.overview);
const MyEnergyData = lazy(routeLoaders.data);
const EnergyMonitoring = lazy(routeLoaders.energy);
const ForecastingPage = lazy(routeLoaders.forecasting);
const BatteryManagement = lazy(routeLoaders.battery);
const ControllerComparison = lazy(routeLoaders.comparison);
const RiskAnalytics = lazy(routeLoaders.risk);
const AdaptiveControl = lazy(routeLoaders.adaptive);
const AIAssistant = lazy(routeLoaders.assistant);
const SimulationExplorer = lazy(routeLoaders.explorer);
const ResearchResults = lazy(routeLoaders.research);
const DocsPage = lazy(routeLoaders.docs);
const AboutPage = lazy(routeLoaders.about);
const OverviewStory = lazy(routeLoaders.overviewStory);

export default function App() {
  useEffect(() => {
    document.documentElement.classList.add('dark');
    document.documentElement.classList.remove('light');
    document.getElementById('cold-start-loader')?.remove();

    const prefetch = () => {
      void Promise.all(Object.entries(routeLoaders).map(([route, load]) => (
        load().catch(error => {
          console.warn(`Could not prefetch the ${route} page`, error);
        })
      )));
    };

    let idleId;
    let timeoutId;
    let observer;
    const schedulePrefetch = () => {
      if ('requestIdleCallback' in window) {
        idleId = window.requestIdleCallback(prefetch, { timeout: 5000 });
      } else {
        timeoutId = window.setTimeout(prefetch, 1500);
      }
    };
    const root = document.getElementById('root');
    if (root?.querySelector('[data-loading-state="route"]')) {
      observer = new MutationObserver(() => {
        if (!root.querySelector('[data-loading-state="route"]')) {
          observer.disconnect();
          schedulePrefetch();
        }
      });
      observer.observe(root, { childList: true, subtree: true });
    } else {
      schedulePrefetch();
    }

    return () => {
      observer?.disconnect();
      if (idleId !== undefined && 'cancelIdleCallback' in window) {
        window.cancelIdleCallback(idleId);
      }
      if (timeoutId !== undefined) window.clearTimeout(timeoutId);
    };
  }, []);

  return (
    <DataSourceProvider>
      <BrowserRouter>
        <Routes>
          <Route path="/" element={<Layout />}>
            <Route path="overview" element={<OverviewStory />} />
            <Route index element={<OverviewDashboard />} />
            <Route path="data" element={<MyEnergyData />} />
            <Route path="energy" element={<EnergyMonitoring />} />
            <Route path="forecasting" element={<ForecastingPage />} />
            <Route path="battery" element={<BatteryManagement />} />
            <Route path="comparison" element={<ControllerComparison />} />
            <Route path="risk" element={<RiskAnalytics />} />
            <Route path="adaptive" element={<AdaptiveControl />} />
            <Route path="assistant" element={<AIAssistant />} />
            <Route path="explorer" element={<SimulationExplorer />} />
            <Route path="research" element={<ResearchResults />} />
            <Route path="docs" element={<DocsPage />} />
            <Route path="about" element={<AboutPage />} />
            <Route path="*" element={<Navigate to="/" replace />} />
          </Route>
        </Routes>
      </BrowserRouter>
    </DataSourceProvider>
  );
}
