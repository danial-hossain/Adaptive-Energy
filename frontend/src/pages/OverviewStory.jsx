import React, { Suspense, lazy, useCallback, useEffect, useRef, useState } from 'react';
import { Link } from 'react-router-dom';
import { ArrowDown, ArrowRight, Pause, Play, Sparkles } from 'lucide-react';
import { storyFactsById } from '../config/storyFacts';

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
    body: 'The PydanticAI agent uses the project’s 18-tool MCP server and retrieval-augmented generation (RAG) sources to answer questions. Any simulation action stays behind an explicit human-approval gate; the guided tour never sends a message or approves an action.',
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

function isTypingTarget(target) {
  return target instanceof HTMLElement
    && (target.isContentEditable || ['INPUT', 'TEXTAREA', 'SELECT'].includes(target.tagName));
}

function factText(fact) {
  if (typeof fact.value === 'string') return fact.value;
  if (fact.unit === 'USD') {
    return `$${fact.value.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
  if (fact.unit === 'USD/h') return `$${fact.value.toFixed(2)}/h`;
  if (fact.unit === 'kW') return `${fact.value.toFixed(2)} kW`;
  if (fact.unit === '%') return `${fact.value.toFixed(1)}%`;
  if (fact.unit === 'fraction') return `${Math.round(fact.value * 100)}%`;
  return `${fact.value} ${fact.unit}`.trim();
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
      {ids.map((group) => {
        const groupIds = Array.isArray(group) ? group : [group];
        const facts = groupIds.map((id) => storyFactsById[id]).filter(Boolean);
        if (!facts.length) return null;
        return (
          <li key={groupIds.join('-')} title={`Source: ${facts.map((fact) => fact.source).join(', ')}`}>
            <strong>{facts.map(factText).join(' · ')}</strong>
            <span>{facts.map((fact) => fact.label).join(' / ')}</span>
          </li>
        );
      })}
    </ul>
  );
}

export default function OverviewStory() {
  const chapterRefs = useRef([]);
  const [activeChapter, setActiveChapter] = useState(0);
  const [playing, setPlaying] = useState(true);
  const [reducedMotion, setReducedMotion] = useState(false);
  const activeTitle = chapters[activeChapter]?.title || chapters[0].title;

  useEffect(() => {
    const preference = window.matchMedia('(prefers-reduced-motion: reduce)');
    const updatePreference = () => {
      setReducedMotion(preference.matches);
      if (preference.matches) setPlaying(false);
    };
    updatePreference();
    preference.addEventListener?.('change', updatePreference);
    return () => preference.removeEventListener?.('change', updatePreference);
  }, []);

  useEffect(() => {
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
  }, []);

  const jumpToChapter = useCallback((index) => {
    const target = chapterRefs.current[index];
    if (!target) return;
    setActiveChapter(index);
    setPlaying(false);
    target.scrollIntoView({ behavior: reducedMotion ? 'instant' : 'smooth', block: 'center' });
  }, [reducedMotion]);

  useEffect(() => {
    if (!playing || reducedMotion) return undefined;
    const timer = window.setTimeout(() => {
      jumpToChapter((activeChapter + 1) % chapters.length);
    }, 8000);
    return () => window.clearTimeout(timer);
  }, [activeChapter, jumpToChapter, playing, reducedMotion]);

  useEffect(() => {
    const onKeyDown = (event) => {
      if (isTypingTarget(event.target) || event.altKey || event.ctrlKey || event.metaKey) return;
      if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
        event.preventDefault();
        const delta = event.key === 'ArrowDown' ? 1 : -1;
        jumpToChapter(Math.max(0, Math.min(chapters.length - 1, activeChapter + delta)));
      } else if (event.code === 'Space' && !['BUTTON', 'A'].includes(event.target.tagName)) {
        event.preventDefault();
        jumpToChapter((activeChapter + 1) % chapters.length);
      } else if (event.key.toLowerCase() === 'p') {
        setPlaying((current) => !current);
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [activeChapter, jumpToChapter]);

  return (
    <div className="overview-story">
      <header className="overview-titlebar">
        <div className="overview-brand">
          <Sparkles size={16} aria-hidden="true" />
          <span>Adaptive Energy Brain · International AI Builders Congress 2026</span>
        </div>
        <span className="overview-current-chapter" aria-live="polite">{activeTitle}</span>
      </header>

      <div className="overview-story-layout">
        <aside className="overview-scene-column" aria-label="Dusk microgrid visualization">
          <div className="overview-scene-sticky">
            {reducedMotion ? (
              <StaticScene activeChapter={activeChapter} reducedMotion />
            ) : (
              <Suspense fallback={<StaticScene activeChapter={activeChapter} />}>
                <ThreeScene activeChapter={activeChapter} />
              </Suspense>
            )}
            <div className="overview-scene-label">
              <span>MICROGRID STORY</span>
              <strong>Evidence before claims</strong>
            </div>
          </div>
        </aside>

        <div className="overview-chapters">
          {chapters.map((chapter, index) => (
            <article
              className={`overview-chapter${activeChapter === index ? ' is-active' : ''}`}
              key={chapter.id}
              ref={(element) => { chapterRefs.current[index] = element; }}
              aria-labelledby={`overview-title-${chapter.id}`}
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
            onClick={() => jumpToChapter(index)}
          >
            <span />
          </button>
        ))}
      </nav>

      <div className="overview-playback">
        <button
          type="button"
          className="button-secondary"
          data-tour="overview-pause"
          aria-pressed={playing}
          onClick={() => setPlaying((current) => !current)}
        >
          {playing ? <Pause size={15} /> : <Play size={15} />}
          {playing ? 'Pause story' : 'Play story'}
        </button>
        <span>Arrow keys · Space · P</span>
      </div>

      <span className="sr-only" aria-live="polite">
        Chapter {activeChapter + 1} of {chapters.length}: {activeTitle}
      </span>
    </div>
  );
}
