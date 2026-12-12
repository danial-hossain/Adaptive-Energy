import React, { createContext, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { useLocation } from 'react-router-dom';
import { tours } from '../../config/tours';
import TourOverlay from './TourOverlay';

const TourContext = createContext(null);
const COMPLETED_PREFIX = 'adaptive-energy:tour-complete:';
const DASHBOARD_TIP_KEY = 'adaptive-energy:dashboard-demo-tip';

function readStorage(key) {
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function writeStorage(key, value) {
  try {
    window.localStorage.setItem(key, value);
  } catch {
    return false;
  }
  return true;
}

export function useTour() {
  const context = useContext(TourContext);
  if (!context) throw new Error('useTour must be used within TourProvider.');
  return context;
}

export default function TourProvider({ children }) {
  const { pathname } = useLocation();
  const [tour, setTour] = useState(null);
  const [auto, setAuto] = useState(false);
  const [toastVisible, setToastVisible] = useState(false);
  const previousPath = useRef(pathname);
  const dashboardTipShown = useRef(false);

  const startTour = useCallback(() => {
    const steps = tours[pathname];
    if (!steps?.length) return;
    setAuto(false);
    setTour({ pathname, steps, index: 0 });
  }, [pathname]);

  const closeTour = useCallback(() => {
    setTour(null);
    setAuto(false);
  }, []);

  const changeStep = useCallback((direction) => {
    setTour((current) => {
      if (!current) return null;
      const nextIndex = current.index + direction;
      if (nextIndex < 0) return current;
      if (nextIndex >= current.steps.length) {
        writeStorage(`${COMPLETED_PREFIX}${current.pathname}`, 'true');
        setAuto(false);
        return null;
      }
      return { ...current, index: nextIndex };
    });
  }, []);

  useEffect(() => {
    if (previousPath.current !== pathname) {
      previousPath.current = pathname;
      setTour(null);
      setAuto(false);
    }
  }, [pathname]);

  useEffect(() => {
    if (pathname !== '/' || dashboardTipShown.current || readStorage(DASHBOARD_TIP_KEY)) return undefined;
    dashboardTipShown.current = true;
    writeStorage(DASHBOARD_TIP_KEY, 'shown');
    setToastVisible(true);
    const timeout = window.setTimeout(() => setToastVisible(false), 7000);
    return () => window.clearTimeout(timeout);
  }, [pathname]);

  useEffect(() => {
    const onKeyDown = (event) => {
      const target = event.target;
      const isTyping = target instanceof HTMLElement
        && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));
      if (isTyping || event.altKey || event.ctrlKey || event.metaKey || tour) return;
      if (event.key.toLowerCase() === 'd') {
        event.preventDefault();
        startTour();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [startTour, tour]);

  const value = { startTour, closeTour, active: Boolean(tour) };

  return (
    <TourContext.Provider value={value}>
      {children}
      {toastVisible && pathname === '/' && (
        <div className="demo-tour-toast" role="status">
          New here? Press Demo for a 60-second tour.
          <button type="button" aria-label="Dismiss tour tip" onClick={() => setToastVisible(false)}>×</button>
        </div>
      )}
      <TourOverlay
        tour={tour}
        auto={auto}
        setAuto={setAuto}
        onChangeStep={changeStep}
        onClose={closeTour}
      />
    </TourContext.Provider>
  );
}
