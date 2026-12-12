import React, { Suspense, lazy, useCallback, useContext, useEffect, useRef, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { ArrowDown, ArrowRight, ChevronLeft, ChevronRight, Pause, Play, Sparkles, X } from 'lucide-react';
import { storyFactsById } from '../config/storyFacts';
import { OverviewModeContext } from '../components/overview/OverviewModeContext';
import { useTour } from '../components/tour/TourProvider';

const ThreeScene = lazy(() => import('../components/overview/ThreeScene'));

const chapters = [
  {
    id: 'hero',
    title: 'Every kilowatt, planned before it’s needed.',
    body: 'Adaptive Energy Brain is a research workspace for understanding energy, testing forecasts, and comparing battery-control strategies. It brings the evidence and its limitations into one place.',
    href: '/',
    link: 'Open Dashboard',
    facts: [['mcpTools']],
  },
  {
    id: 'problem',
    title: 'A microgrid has to balance changing conditions.',
    body: 'Solar output, demand, grid prices, and storage constraints all move over time. The project studies how a campus-style microgrid could plan around that uncertainty; its scenarios are simulations, not live campus telemetry.',
    href: '/research',
    link: 'Read the study',
    facts: [['cvarPeakNoControl']],
  },
  {
    id: 'data',
    title: 'Start with traceable data.',
    body: 'The workspace connects public energy and weather sources, labelled synthetic stress scenarios, and user uploads. OPSD is Germany-wide grid data, not campus data; the checked-in OPSD sample is a synthetic-format fixture.',
    href: '/data',
    link: 'Explore data sources',
    facts: [['nsrdbSource'], ['noaaStation'], ['opsdHours', 'owidSource']],
  },
  {
    id: 'forecast',
    title: 'A forecast is a tool—not a guaranteed win.',
    body: 'On the synthetic held-out test, seasonal persistence scored better than the GNN-Transformer on both reported error metrics. The comparison is shown as measured in the study, not spun as a model victory.',
    href: '/forecasting',
    link: 'Review forecasting',
    facts: [['forecastGnnMae', 'forecastGnnRmse'], ['forecastPersistenceMae', 'forecastPersistenceRmse']],
  },
  {
    id: 'control',
    title: 'Plan storage within physical limits.',
    body: 'The study compares MPC variants, including CVaR-MPC and DRO-MPC, within bounded battery capacity, charge and discharge power, and state of charge. CVaR-MPC reduced the synthetic stress-case peak hourly purchase; these results are not a deployment guarantee.',
    href: '/battery',
    links: [
      { href: '/battery', label: 'See battery storage' },
      { href: '/comparison', label: 'Compare strategies' },
    ],
    facts: [
      ['batteryCapacity', 'batteryChargeLimit', 'batteryDischargeLimit', 'batterySocMinimum', 'batterySocMaximum'],
      ['cvarPeakNoControl', 'cvarPeakAfter'],
      ['cvarReduction'],
    ],
  },
  {
    id: 'risk',
    title: 'Stress tests show how strategies respond.',
    body: 'A rule-based adaptive selector routed among candidate controllers through a synthetic compound-stress trace with no recorded constraint violations. A separate k-NN meta-selector comparison is also synthetic and held out from training.',
    href: '/risk',
    link: 'Review risk and adaptive choice',
    links: [
      { href: '/risk', label: 'Review risk' },
      { href: '/adaptive', label: 'Inspect adaptive choice' },
    ],
    facts: [
      ['adaptiveSteps', 'adaptiveViolations'],
      ['routeGnn', 'routeDro', 'routeCvar'],
      ['metaEpisodes', 'metaTraining', 'metaHeldout', 'metaRegret', 'ruleRegret', 'metaViolations'],
    ],
  },
  {
    id: 'agent',
    title: 'Ask the agent to explain the evidence.',
    body: 'The PydanticAI agent uses the project’s registered MCP tools and retrieval-augmented generation (RAG) sources to answer questions. Any simulation action stays behind an explicit human-approval gate; the guided tour never sends a message or approves an action.',
    href: '/assistant',
    link: 'Open AI Agent',
    facts: ['mcpTools', 'humanApproval'],
  },
  {
    id: 'results',
    title: 'Keep the limitations beside the results.',
    body: 'The documented held-out net cost and its comparison with seasonal persistence are synthetic study outputs. PPO did not outperform the reported causal MPC policies, and the story does not claim an unsupported saving against zero-action.',
    href: '/research',
    link: 'Read results and methods',
    facts: [
      ['testNetCost', 'testPersistenceAdvantage'],
      ['ppoAdjustedCost', 'priceAwareAdjustedCost', 'ppoEvidence'],
    ],
  },
  {
    id: 'try',
    title: 'Explore the workspace yourself.',
    body: 'Choose a page to inspect the dashboard, ask a question, or read the methods. The Demo button can explain the widgets on each route without changing controls or calling tools.',
    href: '/',
    link: 'Open Dashboard',
    facts: [['humanApproval']],
  },
];

const captions = [
  'A research workspace brings energy evidence and its limits together.',
  'The simulated microgrid balances variable solar, demand, prices, and storage.',
  'Public sources inform the study; none is a live campus feed.',
  'Forecast comparisons are evidence, not a promise of better outcomes.',
  'Battery plans stay inside the study’s documented operating limits.',
  'Synthetic stress scenarios test controller behavior and constraint checks.',
  'The assistant explains evidence; simulation actions remain approval-gated.',
  'Reported results keep their synthetic scope and limitations in view.',
  'Explore the workspace and inspect the methods for yourself.',
];

const chapterDurations = chapters.map((_, index) => (index < 3 ? 6000 : 8000));
const storyDuration = chapterDurations.reduce((total, duration) => total + duration, 0);

function isTypingTarget(target) {
  return target instanceof HTMLElement
    && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));
}

function factText(fact) {
  if (typeof fact.value === 'string') return fact.value;
  if (fact.unit === 'USD') {
    return new Intl.NumberFormat('en-US', {
      style: 'currency',
      currency: 'USD',
      minimumFractionDigits: 0,
      maximumFractionDigits: 2,
    }).format(fact.value);
  }
  if (fact.unit === 'USD/h') return `$${Number(fact.value.toFixed(2))}/h`;
  if (fact.unit === 'kW') return `${Number(fact.value.toFixed(2))} kW`;
  if (fact.unit === '%') return `${Number(fact.value.toFixed(1))}%`;
  if (fact.unit === 'fraction') return `${Math.round(fact.value * 100)}%`;
  return `${fact.value} ${fact.unit}`.trim();
}

function factEntries(ids) {
  const facts = ids.flatMap((group) => (Array.isArray(group) ? group : [group]))
    .map((id) => storyFactsById[id])
    .filter(Boolean);
  const byId = new Map(facts.map((fact) => [fact.id, fact]));
  const consumed = new Set();
  const entries = [];

  facts.forEach((fact) => {
    if (consumed.has(fact.id)) return;
    if (fact.id === 'batteryChargeLimit' && byId.has('batteryDischargeLimit')) {
      consumed.add('batteryDischargeLimit');
      entries.push({
        id: 'batteryPowerLimit',
        value: `±${factText(fact)}`,
        label: 'Charge/discharge limit',
        sources: [fact.source, byId.get('batteryDischargeLimit').source],
      });
      return;
    }
    if (fact.id === 'batterySocMinimum' && byId.has('batterySocMaximum')) {
      const maximum = byId.get('batterySocMaximum');
      consumed.add(maximum.id);
      entries.push({
        id: 'batterySocRange',
        value: `SOC ${Math.round(fact.value * 100)}–${Math.round(maximum.value * 100)}%`,
        label: 'State-of-charge range',
        sources: [fact.source, maximum.source],
      });
      return;
    }
    entries.push({
      id: fact.id,
      value: factText(fact),
      label: fact.label,
      sources: [fact.source],
    });
  });

  return entries;
}

function StaticScene({ activeChapter, reducedMotion = false }) {
  return (
    <div
      className={`overview-static-scene chapter-${chapters[activeChapter]?.id || 'hero'}`}
      data-overview-static={reducedMotion ? 'reduced-motion' : 'webgl-unavailable'}
      aria-hidden="true"
    >
      <div className="overview-static-grid" />
      <span className="static-sun" />
      <span className="static-building building-one" />
      <span className="static-building building-two" />
      <span className="static-solar-row" />
      <span className="static-battery" />
      <span className="static-power-line" />
      <span className="static-highlight" />
      <span className="static-scene-caption">Dusk power grid · research visualization</span>
    </div>
  );
}

function FactChips({ ids }) {
  if (!ids?.length) return null;
  return (
    <ul className="overview-fact-chips" aria-label="Source-backed study facts">
      {factEntries(ids).map((fact) => (
        <li key={fact.id} title={`Source: ${fact.sources.join(', ')}`}>
          <strong>{fact.value}</strong>
          <span>{fact.label}</span>
        </li>
      ))}
    </ul>
  );
}

export default function OverviewStory() {
  const chapterRefs = useRef([]);
  const chapterElapsedRef = useRef(0);
  const cinematicRef = useRef(false);
  const fullscreenOwnedRef = useRef(false);
  const autoplayStartedRef = useRef(false);
  const [activeChapter, setActiveChapter] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [ended, setEnded] = useState(false);
  const [chapterElapsed, setChapterElapsed] = useState(0);
  const [reducedMotion, setReducedMotion] = useState(false);
  const { cinematic, setCinematic } = useContext(OverviewModeContext);
  const { startDashboardTour } = useTour();
  const location = useLocation();
  const activeTitle = chapters[activeChapter]?.title || chapters[0].title;
  const activeDuration = chapterDurations[activeChapter] || chapterDurations[0];
  const progressBeforeActive = chapterDurations
    .slice(0, activeChapter)
    .reduce((total, duration) => total + duration, 0);
  const progress = (progressBeforeActive + chapterElapsed) / storyDuration;

  useEffect(() => {
    cinematicRef.current = cinematic;
  }, [cinematic]);

  const startStory = useCallback((requestFullscreen = true) => {
    setActiveChapter(0);
    setChapterElapsed(0);
    chapterElapsedRef.current = 0;
    setEnded(false);
    setPlaying(true);
    cinematicRef.current = true;
    setCinematic(true);
    if (requestFullscreen && !document.fullscreenElement && document.documentElement.requestFullscreen) {
      document.documentElement.requestFullscreen()
        .then(() => {
          if (cinematicRef.current) fullscreenOwnedRef.current = true;
          else document.exitFullscreen?.().catch(() => {});
        })
        .catch(() => {
          fullscreenOwnedRef.current = false;
        });
    }
  }, [setCinematic]);

  const exitStory = useCallback(() => {
    cinematicRef.current = false;
    setCinematic(false);
    setPlaying(false);
    setEnded(false);
    if (fullscreenOwnedRef.current && document.fullscreenElement) {
      fullscreenOwnedRef.current = false;
      document.exitFullscreen?.().catch(() => {});
    }
  }, [setCinematic]);

  const selectChapter = useCallback((index, scroll = false) => {
    const next = Math.max(0, Math.min(chapters.length - 1, index));
    setActiveChapter(next);
    setChapterElapsed(0);
    chapterElapsedRef.current = 0;
    setEnded(false);
    if (scroll && !cinematicRef.current) {
      chapterRefs.current[next]?.scrollIntoView({
        behavior: reducedMotion ? 'instant' : 'smooth',
        block: 'start',
      });
    }
  }, [reducedMotion]);

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const updatePreference = () => setReducedMotion(preference.matches);
    updatePreference();
    preference.addEventListener?.('change', updatePreference);
    return () => preference.removeEventListener?.('change', updatePreference);
  }, []);

  useEffect(() => {
    if (new URLSearchParams(location.search).get('autoplay') !== '1' || autoplayStartedRef.current) return;
    autoplayStartedRef.current = true;
    startStory(false);
  }, [location.search, startStory]);

  useEffect(() => {
    if (cinematic) return undefined;
    const observer = new IntersectionObserver((entries) => {
      const visible = entries
        .filter((entry) => entry.isIntersecting)
        .sort((left, right) => right.intersectionRatio - left.intersectionRatio)[0];
      if (!visible) return;
      const index = chapterRefs.current.indexOf(visible.target);
      if (index >= 0) setActiveChapter(index);
    }, { threshold: [0.25, 0.5, 0.75], rootMargin: '-15% 0px -15% 0px' });

    chapterRefs.current.forEach((element) => element && observer.observe(element));
    return () => observer.disconnect();
  }, [cinematic]);

  useEffect(() => {
    if (!cinematic || !playing || ended) return undefined;
    const startedAt = performance.now() - chapterElapsedRef.current;
    const timer = window.setInterval(() => {
      const elapsed = performance.now() - startedAt;
      if (elapsed < activeDuration) {
        chapterElapsedRef.current = elapsed;
        setChapterElapsed(elapsed);
        return;
      }
      chapterElapsedRef.current = 0;
      setChapterElapsed(0);
      if (activeChapter === chapters.length - 1) {
        setChapterElapsed(activeDuration);
        chapterElapsedRef.current = activeDuration;
        setPlaying(false);
        setEnded(true);
      } else {
        setActiveChapter(activeChapter + 1);
      }
    }, 100);
    return () => window.clearInterval(timer);
  }, [activeChapter, activeDuration, cinematic, ended, playing]);

  useEffect(() => {
    const onFullscreenChange = () => {
      if (fullscreenOwnedRef.current && !document.fullscreenElement && cinematicRef.current) {
        fullscreenOwnedRef.current = false;
        exitStory();
      }
    };
    document.addEventListener('fullscreenchange', onFullscreenChange);
    return () => document.removeEventListener('fullscreenchange', onFullscreenChange);
  }, [exitStory]);

  useEffect(() => () => {
    cinematicRef.current = false;
    setCinematic(false);
    if (fullscreenOwnedRef.current && document.fullscreenElement) {
      fullscreenOwnedRef.current = false;
      document.exitFullscreen?.().catch(() => {});
    }
  }, [setCinematic]);

  useEffect(() => {
    const onKeyDown = (event) => {
      if (isTypingTarget(event.target) || event.altKey || event.ctrlKey || event.metaKey) return;
      if (cinematicRef.current) {
        if (event.key === 'Escape') {
          event.preventDefault();
          exitStory();
        } else if (event.code === 'Space') {
          event.preventDefault();
          if (ended) startStory(false);
          else setPlaying((current) => !current);
        } else if (event.key === 'ArrowLeft') {
          event.preventDefault();
          selectChapter(activeChapter - 1);
        } else if (event.key === 'ArrowRight') {
          event.preventDefault();
          selectChapter(activeChapter + 1);
        }
        return;
      }
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const delta = event.key === 'ArrowDown' ? 1 : -1;
        selectChapter(activeChapter + delta, true);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeChapter, ended, exitStory, selectChapter, startStory]);

  const playPause = () => {
    if (ended) startStory(false);
    else setPlaying((current) => !current);
  };

  return (
    <div className={`overview-story${cinematic ? ' is-cinematic' : ''}${ended ? ' is-ended' : ''}`}>
      <div className="overview-scene-backdrop">
        {reducedMotion ? (
          <StaticScene activeChapter={activeChapter} reducedMotion />
        ) : (
          <Suspense fallback={<StaticScene activeChapter={activeChapter} />}>
            <ThreeScene activeChapter={activeChapter} />
          </Suspense>
        )}
      </div>
      <header className="overview-titlebar">
        <div className="overview-brand">
          <Sparkles size={16} aria-hidden="true" />
          <span>Adaptive Energy Brain · International AI Builders Congress 2026</span>
        </div>
        <span className="overview-current-chapter" aria-live="polite">{activeTitle}</span>
        {!cinematic && (
          <button type="button" className="overview-header-play" onClick={() => startStory(true)}>
            <Play size={14} fill="currentColor" aria-hidden="true" /> Play story
          </button>
        )}
      </header>
      <div className="overview-scene-label" aria-hidden="true">
        <span>MICROGRID STORY</span>
        <strong>Evidence before claims</strong>
      </div>

      <div className="overview-story-layout">
        <div className="overview-chapters">
          {chapters.map((chapter, index) => (
            <article
              className={`overview-chapter${activeChapter === index ? ' is-active' : ''}`}
              key={chapter.id}
              ref={(element) => { chapterRefs.current[index] = element; }}
              aria-labelledby={`overview-title-${chapter.id}`}
              aria-hidden={cinematic && activeChapter !== index ? 'true' : undefined}
            >
              <div className="overview-chapter-meta">
                <span>Chapter {index + 1}</span>
                <span>{chapter.id === 'results' ? 'Evidence' : chapter.id === 'try' ? 'Your turn' : 'Research story'}</span>
              </div>
              {index === 0
                ? <h1 id={`overview-title-${chapter.id}`}>{chapter.title}</h1>
                : <h2 id={`overview-title-${chapter.id}`}>{chapter.title}</h2>}
              <p>{chapter.body}</p>
              <FactChips ids={chapter.facts} />
              {chapter.id === 'try' ? (
                <div className="overview-try-actions" data-tour="overview-chapter-links">
                  <Link to="/" className="button-primary">Open Dashboard <ArrowRight size={15} /></Link>
                  <Link to="/assistant" className="button-secondary">Ask the AI Agent <ArrowRight size={15} /></Link>
                  <Link to="/docs" className="button-secondary">Read the Docs <ArrowRight size={15} /></Link>
                  <button type="button" className="button-secondary" onClick={() => document.querySelector('.demo-tour-launcher')?.click()}>
                    Start the demo tour <ArrowDown size={15} />
                  </button>
                </div>
              ) : (
                <div className="overview-chapter-links">
                  {(chapter.links || [{ href: chapter.href, label: chapter.link }]).map(({ href, label }) => (
                    <Link to={href} className="overview-chapter-link" key={href}>
                      {label} <ArrowRight size={15} aria-hidden="true" />
                    </Link>
                  ))}
                </div>
              )}
              {index === 0 && (
                <button type="button" className="overview-hero-play" onClick={() => startStory(true)}>
                  <Play size={15} fill="currentColor" aria-hidden="true" /> Play story
                </button>
              )}
            </article>
          ))}
        </div>
      </div>

      <nav className="overview-progress-rail" aria-label="Overview chapters">
        {chapters.map((chapter, index) => (
          <button
            type="button"
            key={chapter.id}
            className={activeChapter === index ? 'is-active' : ''}
            aria-label={`Go to chapter ${index + 1}: ${chapter.title}`}
            aria-current={activeChapter === index ? 'step' : undefined}
            data-tour={index === 0 ? 'overview-progress-rail' : undefined}
            onClick={() => selectChapter(index, true)}
          >
            <span />
          </button>
        ))}
      </nav>

      {cinematic && !ended && (
        <section className="overview-cinematic-controls" aria-label="Story playback controls">
          <p className="overview-subtitle" aria-live="polite">{captions[activeChapter]}</p>
          <div className="overview-cinematic-progress">
            <div className="overview-progress-track" role="progressbar" aria-label="Story progress" aria-valuenow={Math.round(progress * 100)} aria-valuemin="0" aria-valuemax="100">
              <span style={{ width: `${Math.min(100, progress * 100)}%` }} />
            </div>
            <div className="overview-chapter-ticks">
              {chapters.map((chapter, index) => {
                const tick = chapterDurations.slice(0, index).reduce((total, duration) => total + duration, 0) / storyDuration * 100;
                return (
                  <button
                    type="button"
                    key={chapter.id}
                    className={index === activeChapter ? 'is-active' : ''}
                    style={{ left: `${tick}%` }}
                    aria-label={`Jump to chapter ${index + 1}`}
                    onClick={() => selectChapter(index)}
                  />
                );
              })}
            </div>
          </div>
          <div className="overview-cinematic-actions">
            <span className="overview-chapter-counter">CH {activeChapter + 1} / {chapters.length}</span>
            <button type="button" aria-label="Previous chapter" onClick={() => selectChapter(activeChapter - 1)} disabled={activeChapter === 0}>
              <ChevronLeft size={17} />
            </button>
            <button type="button" data-tour="overview-pause" aria-label={playing ? 'Pause story' : 'Play story'} aria-pressed={playing} onClick={playPause}>
              {playing ? <Pause size={16} /> : <Play size={16} />}
            </button>
            <button type="button" aria-label="Next chapter" onClick={() => selectChapter(activeChapter + 1)} disabled={activeChapter === chapters.length - 1}>
              <ChevronRight size={17} />
            </button>
            <span className="overview-no-audio">NO AUDIO</span>
            <button type="button" className="overview-exit-control" onClick={exitStory}>
              <X size={15} /> Exit
            </button>
          </div>
        </section>
      )}

      {cinematic && ended && (
        <section className="overview-end-card" aria-labelledby="overview-end-title">
          <span className="overview-end-eyebrow">THE STORY SO FAR</span>
          <h2 id="overview-end-title">Evidence before claims.</h2>
          <p>Continue into the research workspace, explore the dashboard tour, or watch this story again.</p>
          <div className="overview-end-actions">
            <button type="button" className="button-primary" onClick={startDashboardTour}>Start Dashboard tour</button>
            <Link to="/" className="button-secondary" onClick={exitStory}>Open Dashboard</Link>
            <button type="button" className="button-secondary" onClick={() => startStory(false)}>Watch again</button>
            <button type="button" className="overview-end-exit" onClick={exitStory}>Exit story</button>
          </div>
        </section>
      )}

      <span className="sr-only" aria-live="polite">
        Chapter {activeChapter + 1} of {chapters.length}: {activeTitle}
      </span>
    </div>
  );
}
