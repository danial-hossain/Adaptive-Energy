import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { ArrowRight, BatteryCharging, Bot, Database, Sparkles, Sun, Zap } from 'lucide-react';
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { api } from '../api/client';
import { useDataSource } from '../context/DataSourceContext';

const PLANNING_PROMPT = "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC";

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
}

function numberOrUnavailable(value, suffix = '') {
  return Number.isFinite(value) ? `${new Intl.NumberFormat().format(value)}${suffix}` : 'Unavailable';
}

function moneyOrUnavailable(value) {
  return Number.isFinite(value)
    ? new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 0 }).format(value)
    : 'Unavailable';
}

function numericValue(value) {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

export default function OverviewDashboard() {
  const navigate = useNavigate();
  const { source, analysis, activeMeta } = useDataSource();
  const [overview, setOverview] = useState(null);
  const [series, setSeries] = useState([]);
  const [illustrative, setIllustrative] = useState(true);
  const [assistantStatus, setAssistantStatus] = useState(null);
  const [question, setQuestion] = useState('');

  useEffect(() => {
    api.getOverview().then(setOverview).catch(() => setOverview(null));
    api.getTimeseries({ limit: 24 }).then(result => {
      setSeries(Array.isArray(result?.data) ? result.data : []);
      setIllustrative(result?._data_source === 'saved_or_illustrative');
    }).catch(() => { setSeries([]); setIllustrative(true); });
    api.getAssistantStatus().then(setAssistantStatus).catch(() => setAssistantStatus(null));
  }, []);

  const chartData = useMemo(() => {
    const records = source !== 'none' && Array.isArray(analysis?.records)
      ? analysis.records
      : series;
    return records.slice(-24).map((row, index) => {
      const soc = numericValue(row.battery_soc);
      return {
        label: row.timestamp ? new Date(row.timestamp).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : `Step ${index + 1}`,
        demand_kw: numericValue(row.demand_kw),
        solar_kw: numericValue(row.solar_kw),
        battery_soc_pct: soc === null ? null : (soc <= 1 ? soc * 100 : soc),
      };
    });
  }, [source, analysis, series]);

  const kpis = overview?.dashboard_kpis || {};
  const uploaded = source !== 'none' && Boolean(activeMeta);
  const chartLabel = uploaded
    ? `Uploaded data · origin unverified (${activeMeta.name})`
    : illustrative
      ? 'Illustrative sample data · not measured'
      : 'Synthetic reference case-study data';
  const providerName = assistantStatus?.default_provider === 'ollama'
    ? 'Ollama'
    : assistantStatus?.default_provider === 'gemini'
      ? 'Gemini'
      : 'Unavailable';
  const configuredModel = assistantStatus?.providers?.[assistantStatus?.default_provider]?.model;

  const openAgent = prompt => navigate('/assistant', {
    state: { initialPrompt: prompt || question.trim() || PLANNING_PROMPT },
  });

  return (
    <div className="dashboard-page space-y-6">
      <section className="dashboard-hero">
        <div>
          <span className="dashboard-chip"><Sparkles size={14} /> ENERGY OPERATIONS</span>
          <h1>{greeting()}, grid operator</h1>
          <p>Monitor energy flows, compare verified study results, and plan battery decisions with clear data provenance.</p>
        </div>
        <div className="dashboard-actions">
          <button className="button-primary" onClick={() => openAgent(PLANNING_PROMPT)}>
            <Zap size={17} /> Plan tomorrow's schedule
          </button>
          <Link className="button-secondary" to="/data"><Database size={16} /> Upload energy data</Link>
        </div>
      </section>

      <section className="dashboard-kpis" aria-label="Energy system key performance indicators">
        <article className="surface dashboard-kpi">
          <span>Lowest deployable net cost</span>
          <strong>{moneyOrUnavailable(kpis.lowest_deployable_net_cost_usd)}</strong>
          <small>{kpis.lowest_deployable_controller || 'No saved benchmark result'}</small>
        </article>
        <article className="surface dashboard-kpi">
          <span>Battery capacity & limits</span>
          <strong>{numberOrUnavailable(kpis.battery_capacity_kwh, ' kWh')}</strong>
          <small>Charge {numberOrUnavailable(kpis.battery_charge_limit_kw, ' kW')} · Discharge {numberOrUnavailable(kpis.battery_discharge_limit_kw, ' kW')}</small>
        </article>
        <article className="surface dashboard-kpi">
          <span>CVaR peak purchase reduction</span>
          <strong>{numberOrUnavailable(kpis.cvar_peak_purchase_reduction_pct, '%')}</strong>
          <small>Unavailable unless a saved CVaR result reports it</small>
        </article>
        <article className="surface dashboard-kpi">
          <span>Adaptive selector violations</span>
          <strong>{numberOrUnavailable(kpis.adaptive_selector_constraint_violations)}</strong>
          <small>Unavailable unless a saved selector trajectory reports it</small>
        </article>
      </section>

      <section className="dashboard-main-grid">
        <article className="surface dashboard-chart-panel">
          <div className="dashboard-panel-heading">
            <div><span className="eyebrow">ENERGY FLOW</span><h2>Demand, solar and battery state</h2></div>
            <Link to="/energy" className="text-link">Explore energy <ArrowRight size={15} /></Link>
          </div>
          <p className="dashboard-source-label" role="note">{chartLabel}</p>
          <div className="dashboard-chart">
            {chartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={chartData} margin={{ top: 10, right: 12, left: 0, bottom: 0 }}>
                  <CartesianGrid stroke="rgba(255,255,255,0.12)" strokeDasharray="3 5" />
                  <XAxis dataKey="label" stroke="#a9b8e6" fontSize={10} tickLine={false} />
                  <YAxis yAxisId="power" stroke="#a9b8e6" fontSize={10} unit=" kW" tickLine={false} />
                  <YAxis yAxisId="soc" orientation="right" stroke="#a9b8e6" fontSize={10} unit="%" domain={[0, 100]} tickLine={false} />
                  <Tooltip />
                  <Legend />
                  <Line yAxisId="power" dataKey="solar_kw" name="Solar (kW)" stroke="#fbbf24" strokeWidth={2} dot={false} connectNulls />
                  <Line yAxisId="power" dataKey="demand_kw" name="Demand (kW)" stroke="#fb7185" strokeWidth={2} dot={false} connectNulls />
                  <Line yAxisId="soc" dataKey="battery_soc_pct" name="Battery SOC (%)" stroke="#3ee8ff" strokeWidth={2} strokeDasharray="6 4" dot={false} connectNulls />
                </LineChart>
              </ResponsiveContainer>
            ) : <p className="dashboard-unavailable">No time-series data is available for this selection.</p>}
          </div>
        </article>

        <aside className="surface dashboard-agent-panel" aria-label="AI agent panel">
          <div className="dashboard-panel-heading">
            <div><span className="eyebrow">ASSIST</span><h2>AI Agent</h2></div>
            <span className="agent-status-badge"><Bot size={14} /> {providerName}{configuredModel ? ` · ${configuredModel}` : ''}</span>
          </div>
          <p>Ask the agent to compare the saved controller evidence or prepare a battery plan. Simulations stay behind the approval gate.</p>
          <div className="agent-suggestion">
            <BatteryCharging size={18} />
            <span>Plan tomorrow and compare GNN-MPC, CVaR-MPC and DRO-MPC.</span>
          </div>
          <form onSubmit={event => { event.preventDefault(); openAgent(question); }} className="dashboard-agent-form">
            <label htmlFor="dashboard-agent-question">Ask the agent</label>
            <textarea
              id="dashboard-agent-question"
              rows={3}
              maxLength={4000}
              value={question}
              onChange={event => setQuestion(event.target.value)}
              placeholder="Ask about energy plans, forecasts, or controller results..."
            />
            <button type="submit" className="button-primary"><Bot size={16} /> Open agent chat</button>
          </form>
          <Link to="/assistant" className="text-link">Open full agent workspace <ArrowRight size={15} /></Link>
        </aside>
      </section>
    </div>
  );
}
