import React, { useCallback, useEffect, useRef, useState } from 'react';
import { ArrowLeft, ArrowRight, X } from 'lucide-react';

function isReducedMotion() {
  return window.matchMedia?.('(prefers-reduced-motion: reduce)').matches || false;
}

export default function TourOverlay({ tour, auto, setAuto, onChangeStep, onClose }) {
  const panelRef = useRef(null);
  const targetRef = useRef(null);
  const [target, setTarget] = useState(null);
  const [targetRect, setTargetRect] = useState(null);
  const [panelPosition, setPanelPosition] = useState(null);
  const step = tour?.steps[tour.index];

  const moveToNext = useCallback(() => onChangeStep(1), [onChangeStep]);

  useEffect(() => {
    if (!tour || !step) {
      setTarget(null);
      setTargetRect(null);
      setPanelPosition(null);
      return undefined;
    }

    let timeout;
    let elapsed = 0;
    let cancelled = false;
    if (step.target === 'sidebar-data-source' && window.innerWidth <= 767) {
      const sidebar = document.querySelector('.app-sidebar');
      if (sidebar && !sidebar.classList.contains('is-open')) {
        document.querySelector('.mobile-menu-toggle')?.click();
      }
    }
    setTarget(null);
    setTargetRect(null);

    const locate = () => {
      if (cancelled) return;
      const element = document.querySelector(`[data-tour="${step.target}"]`);
      const rect = element?.getBoundingClientRect();
      if (element && rect && rect.width > 0 && rect.height > 0) {
        targetRef.current = element;
        element.scrollIntoView({ behavior: isReducedMotion() ? 'instant' : 'smooth', block: 'center', inline: 'nearest' });
        setTarget(element);
        timeout = window.setTimeout(() => {
          if (!cancelled) setTargetRect(targetRef.current?.getBoundingClientRect() || null);
        }, isReducedMotion() ? 0 : 280);
      } else if (elapsed >= 1800) {
        moveToNext();
      } else {
        elapsed += 150;
        timeout = window.setTimeout(locate, 150);
      }
    };
    locate();
    return () => {
      cancelled = true;
      window.clearTimeout(timeout);
    };
  }, [tour?.pathname, tour?.index, step, moveToNext]);

  useEffect(() => {
    if (!tour || !target) return undefined;
    const updatePanelPosition = () => {
      const rect = target.getBoundingClientRect();
      const expanded = {
        top: Math.max(0, rect.top - 6),
        left: Math.max(0, rect.left - 6),
        right: Math.min(window.innerWidth, rect.right + 6),
        bottom: Math.min(window.innerHeight, rect.bottom + 6),
      };
      setTargetRect((current) => current
        && current.top === expanded.top
        && current.left === expanded.left
        && current.right === expanded.right
        && current.bottom === expanded.bottom
        ? current
        : expanded);
      const panel = panelRef.current;
      if (!panel) return;
      const panelRect = panel.getBoundingClientRect();
      const mobile = window.innerWidth <= 650;
      if (mobile) {
        setPanelPosition({
          left: 12,
          top: Math.max(12, window.innerHeight - panelRect.height - 12),
          width: Math.max(280, window.innerWidth - 24),
        });
        return;
      }
      const panelWidth = Math.min(380, window.innerWidth - 32);
      let left = expanded.right + 18;
      if (left + panelWidth > window.innerWidth - 12) left = expanded.left - panelWidth - 18;
      left = Math.max(12, Math.min(left, window.innerWidth - panelWidth - 12));
      const top = Math.max(12, Math.min(expanded.top, window.innerHeight - panelRect.height - 12));
      setPanelPosition({ left, top, width: panelWidth });
    };
    updatePanelPosition();
    window.addEventListener('resize', updatePanelPosition);
    window.addEventListener('scroll', updatePanelPosition, true);
    const observer = new ResizeObserver(updatePanelPosition);
    observer.observe(target);
    if (panelRef.current) observer.observe(panelRef.current);
    return () => {
      window.removeEventListener('resize', updatePanelPosition);
      window.removeEventListener('scroll', updatePanelPosition, true);
      observer.disconnect();
    };
  }, [tour?.pathname, tour?.index, target, targetRect?.top, targetRect?.left, targetRect?.right, targetRect?.bottom]);

  useEffect(() => {
    if (!tour || !target) return;
    panelRef.current?.focus();
  }, [tour?.index, target, Boolean(targetRect)]);

  useEffect(() => {
    if (!tour || !auto) return undefined;
    const timeout = window.setTimeout(moveToNext, 6000);
    return () => window.clearTimeout(timeout);
  }, [tour, auto, moveToNext]);

  useEffect(() => {
    if (!tour) return undefined;
    const trapKeys = (event) => {
      if (event.key === 'Escape') {
        event.preventDefault();
        event.stopPropagation();
        onClose();
        document.querySelector('.demo-tour-launcher')?.focus();
        return;
      }
      if (event.key !== 'Tab') return;
      const focusable = panelRef.current?.querySelectorAll('button:not(:disabled), [href], input:not(:disabled), [tabindex]:not([tabindex="-1"])');
      if (!focusable?.length) return;
      const first = focusable[0];
      const last = focusable[focusable.length - 1];
      const panelContainsFocus = panelRef.current?.contains(document.activeElement);
      if (event.shiftKey && (!panelContainsFocus || document.activeElement === first)) {
        event.preventDefault();
        last.focus();
      } else if (!event.shiftKey && (!panelContainsFocus || document.activeElement === last)) {
        event.preventDefault();
        first.focus();
      }
    };
    document.addEventListener('keydown', trapKeys, true);
    return () => document.removeEventListener('keydown', trapKeys, true);
  }, [tour, onClose]);

  if (!tour || !step || !targetRect) return null;

  const panelStyle = panelPosition
    ? { left: `${panelPosition.left}px`, top: `${panelPosition.top}px`, width: `${panelPosition.width}px` }
    : undefined;
  const topStyle = { top: 0, left: 0, width: '100vw', height: `${targetRect.top}px` };
  const leftStyle = { top: `${targetRect.top}px`, left: 0, width: `${targetRect.left}px`, height: `${Math.max(0, targetRect.bottom - targetRect.top)}px` };
  const rightStyle = { top: `${targetRect.top}px`, left: `${targetRect.right}px`, width: `${Math.max(0, window.innerWidth - targetRect.right)}px`, height: `${Math.max(0, targetRect.bottom - targetRect.top)}px` };
  const bottomStyle = { top: `${targetRect.bottom}px`, left: 0, width: '100vw', height: `${Math.max(0, window.innerHeight - targetRect.bottom)}px` };
  return (
    <div className="tour-overlay" aria-label="Guided tour">
      <div className="tour-curtain" style={topStyle} aria-hidden="true" />
      <div className="tour-curtain" style={leftStyle} aria-hidden="true" />
      <div className="tour-curtain" style={rightStyle} aria-hidden="true" />
      <div className="tour-curtain" style={bottomStyle} aria-hidden="true" />
      <div
        className="tour-spotlight"
        style={{
          top: `${targetRect.top}px`,
          left: `${targetRect.left}px`,
          width: `${Math.max(0, targetRect.right - targetRect.left)}px`,
          height: `${Math.max(0, targetRect.bottom - targetRect.top)}px`,
        }}
        aria-hidden="true"
      />

      <section
        ref={panelRef}
        className="tour-popover"
        role="dialog"
        aria-modal="true"
        aria-labelledby="tour-step-title"
        aria-describedby="tour-step-copy"
        tabIndex={-1}
        style={panelStyle}
      >
        <div className="tour-popover-top">
          <span>Step {tour.index + 1} of {tour.steps.length}</span>
          <button type="button" aria-label="Close tour" onClick={onClose}><X size={16} /></button>
        </div>
        <div className="tour-progress" role="progressbar" aria-valuemin={0} aria-valuemax={tour.steps.length} aria-valuenow={tour.index + 1}>
          <span style={{ width: `${((tour.index + 1) / tour.steps.length) * 100}%` }} />
        </div>
        <div aria-live="polite">
          <h2 id="tour-step-title">{step.title}</h2>
          <p id="tour-step-copy">{step.text}</p>
        </div>
        <button
          type="button"
          className="tour-auto-toggle"
          aria-pressed={auto}
          onClick={() => setAuto((current) => !current)}
        >
          Auto <span>{auto ? 'On' : 'Off'}</span>
        </button>
        <div className="tour-popover-actions">
          <button type="button" className="button-secondary" disabled={tour.index === 0} onClick={() => onChangeStep(-1)}>
            <ArrowLeft size={14} /> Back
          </button>
          <button type="button" className="button-primary" onClick={moveToNext}>
            {tour.index === tour.steps.length - 1 ? 'Finish' : 'Next'} <ArrowRight size={14} />
          </button>
          <button type="button" className="tour-skip" onClick={onClose}>Skip tour</button>
        </div>
      </section>
    </div>
  );
}
