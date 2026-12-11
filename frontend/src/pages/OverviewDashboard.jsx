import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Area, CartesianGrid, ComposedChart, Legend, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Database, Zap } from 'lucide-react';
import { api } from '../api/client';
import DashboardAgentPanel from '../components/DashboardAgentPanel';
import { useDataSource } from '../context/DataSourceContext';
import { formatTimeLabel } from '../utils/formatters';

const PLANNING_PROMPT = "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC.";

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
}

function moneyOrUnavailable(value, suffix = '') {
  return Number.isFinite(value)
    ? `${new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(value)}${suffix}`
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
  const [series, setSeries] = useState(null);
  const [assistantStatus, setAssistantStatus] = useState(null);

  useEffect(() => {
    api.getOverview().then(setOverview).catch(() => setOverview(null));
    api.getTimeseries({ limit: 24 }).then(setSeries).catch(() => setSeries(null));
    api.getAssistantStatus().then(setAssistantStatus).catch(() => setAssistantStatus(null));
  }, []);

  const uploaded = source !== 'none' && Boolean(activeMeta);
  const localTimezone = uploaded
    ? activeMeta?.local_timezone || activeMeta?.provenance?.local_timezone || activeMeta?.timezone || activeMeta?.provenance?.timezone
    : series?.local_timezone;
  const chartData = useMemo(() => {
    const records = uploaded && Array.isArray(analysis?.records)
      ? analysis.records
      : Array.isArray(series?.data) ? series.data : [];
    return records.slice(0, 24).map((row, index) => {
      const rawSoc = numericValue(row.battery_soc ?? row.battery_soc_after ?? row.soc_end);
      return {
        label: formatTimeLabel(row.timestamp ?? row.timestamp_utc, index, localTimezone),
        demand_kw: numericValue(row.demand_kw ?? row.campus_demand_kw ?? row.load_kw),
        solar_kw: numericValue(row.solar_kw ?? row.solar_available_kw ?? row.pv_available_kw),
        battery_soc_pct: rawSoc === null ? null : rawSoc <= 1 ? rawSoc * 100 : rawSoc,
      };
    });
  }, [uploaded, analysis, series, localTimezone]);

  const kpis = overview?.dashboard_kpis || {};
  const selectedDataLabel = source === 'opsd-DE'
    ? activeMeta?.provenance?.synthetic
      ? 'Synthetic OPSD-format fixture · Germany-shaped columns'
      : 'OPSD Germany · country-level grid observations'
    : uploaded
    ? `Uploaded data · origin unverified (${activeMeta?.name || 'user dataset'})`
    : series?.synthetic || series?._data_source === 'saved_or_illustrative'
      ? 'Illustrative synthetic day'
      : 'Synthetic reference case-study data';
  const openAgent = () => navigate('/assistant', { state: { initialPrompt: PLANNING_PROMPT } });

  return (
    <div className="dashboard-page">
      <section className="dashboard-hero">
        <span className="dashboard-chip">● Renewable microgrid · risk-aware control</span>
        <h1>{greeting()}, grid operator</h1>
        <p>Forecast solar and demand, schedule the battery, and hedge price risk with CVaR and DRO, then ask the agent to plan the next 24 hours.</p>
        <div className="dashboard-actions">
          <button className="button-primary" onClick={openAgent}><Zap size={16} aria-hidden="true" /> Plan tomorrow&apos;s schedule</button>
          <Link className="button-secondary" to="/data"><Database size={15} aria-hidden="true" /> Upload energy data</Link>
        </div>
      </section>

      <section className="dashboard-kpis" aria-label="Published study key performance indicators">
        <article className="surface dashboard-kpi">
          <span>Lowest deployable net cost</span>
          <strong>{moneyOrUnavailable(kpis.lowest_deployable_net_cost_usd)}</strong>
          <small>GNN-Transformer MPC · {moneyOrUnavailable(kpis.lowest_deployable_savings_usd)} below seasonal persistence</small>
          <Link className="kpi-source" to="/research">Published study result (synthetic)</Link>
        </article>
        <article className="surface dashboard-kpi">
          <span>Battery capacity &amp; limits</span>
          <strong>{Number.isFinite(kpis.battery_capacity_kwh) ? `${kpis.battery_capacity_kwh} kWh` : 'Unavailable'}</strong>
          <small>±{kpis.battery_charge_limit_kw ?? 'Unavailable'} kW · SOC {Number.isFinite(kpis.battery_soc_min) ? `${Math.round(kpis.battery_soc_min * 100)}–${Math.round(kpis.battery_soc_max * 100)}%` : 'unavailable'}</small>
          <Link className="kpi-source" to="/research">Published study result (synthetic)</Link>
        </article>
        <article className="surface dashboard-kpi">
          <span>Peak purchase under stress</span>
          <strong>{moneyOrUnavailable(kpis.cvar_peak_purchase_cvar_usd_per_hour, '/h')}</strong>
          <small>CVaR-MPC · <em>{kpis.cvar_peak_purchase_reduction_pct ?? 'Unavailable'}% lower</em> than {moneyOrUnavailable(kpis.cvar_peak_purchase_zero_action_usd_per_hour, '/h')}</small>
          <Link className="kpi-source" to="/research">Published study result (synthetic)</Link>
        </article>
        <article className="surface dashboard-kpi">
          <span>Adaptive selector, 71 h stress</span>
          <strong>{Number.isFinite(kpis.adaptive_selector_constraint_violations) ? `${kpis.adaptive_selector_constraint_violations} violations` : 'Unavailable'}</strong>
          <small>GNN {kpis.adaptive_selector_routing_pct?.gnn_mpc ?? 'Unavailable'}% · DRO {kpis.adaptive_selector_routing_pct?.dro_mpc ?? 'Unavailable'}% · CVaR {kpis.adaptive_selector_routing_pct?.cvar_mpc ?? 'Unavailable'}%</small>
          <Link className="kpi-source" to="/research">Published study result (synthetic)</Link>
        </article>
      </section>

      <section className="dashboard-main-grid">
        <article className="surface dashboard-chart-panel">
          <div className="dashboard-panel-heading">
            <h2>Solar, demand and battery over a day</h2>
            <span className="dashboard-source-label">{selectedDataLabel}</span>
          </div>
          <div className="dashboard-chart" role="img" aria-label={`Solar generation, electricity demand and battery state of charge. ${selectedDataLabel}.`}>
            {chartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData} margin={{ top: 16, right: 4, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="solarArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#fbbf24" stopOpacity=".42" />
                      <stop offset="100%" stopColor="#fbbf24" stopOpacity=".02" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(255,255,255,.12)" vertical={false} />
                  <XAxis
                    dataKey="label"
                    stroke="#a9b8e6"
                    tickLine={false}
                    axisLine={false}
                    minTickGap={24}
                  />
                  <YAxis yAxisId="power" stroke="#a9b8e6" tickLine={false} axisLine={false} />
                  <YAxis yAxisId="soc" orientation="right" stroke="#a9b8e6" tickLine={false} axisLine={false} domain={[0, 100]} unit="%" />
                  <Tooltip
                    contentStyle={{ background: 'rgba(8,18,52,.94)', border: '1px solid rgba(160,200,255,.22)', borderRadius: 10, color: '#f0f5ff' }}
                    labelStyle={{ color: '#dce8ff' }}
                  />
                  <Legend verticalAlign="top" align="left" height={28} />
                  <Area yAxisId="power" type="monotone" dataKey="solar_kw" name="Solar (kW)" stroke="#fbbf24" strokeWidth={2} fill="url(#solarArea)" connectNulls />
                  <Line yAxisId="power" type="monotone" dataKey="demand_kw" name="Demand (kW)" stroke="#fb7185" strokeWidth={2} dot={false} connectNulls />
                  <Line yAxisId="soc" type="monotone" dataKey="battery_soc_pct" name="Battery SOC % (right)" stroke="#3ee8ff" strokeWidth={2} strokeDasharray="6 4" dot={false} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
            ) : <p className="dashboard-unavailable">A synthetic 24-hour chart is unavailable.</p>}
          </div>
          <p className="dashboard-chart-timezone">Time zone: {localTimezone || 'local time'}</p>
        </article>
        <DashboardAgentPanel status={assistantStatus} />
      </section>
    </div>
  );
}
