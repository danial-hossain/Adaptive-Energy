import React, { useEffect, useMemo, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { Area, CartesianGrid, ComposedChart, Line, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import { Info } from 'lucide-react';
import { api } from '../api/client';
import DashboardAgentPanel from '../components/DashboardAgentPanel';
import { useDataSource } from '../context/DataSourceContext';
import { buildLocalDayChart, formatDashboardHour } from '../utils/dashboardChart';
import { PrimaryButton, SecondaryButton } from '../components/DesignSystem';

const PLANNING_PROMPT = "Plan tomorrow's battery schedule and compare GNN-MPC, CVaR-MPC and DRO-MPC.";
const CHART_TICKS = [0, 4, 8, 12, 16, 20, 24];

function greeting() {
  const hour = new Date().getHours();
  return hour < 12 ? 'Good morning' : hour < 18 ? 'Good afternoon' : 'Good evening';
}

function moneyOrUnavailable(value, suffix = '') {
  return Number.isFinite(value)
    ? `${new Intl.NumberFormat(undefined, { style: 'currency', currency: 'USD', maximumFractionDigits: 2 }).format(value)}${suffix}`
    : 'Unavailable';
}

function savingsDescription(kpis) {
  const savings = moneyOrUnavailable(kpis.lowest_deployable_savings_usd);
  if (kpis.savings_comparison === 'zero-action') return `${savings} saved vs no control`;
  return `${savings} below ${kpis.savings_comparison || 'the reference baseline'}`;
}

export default function OverviewDashboard() {
  const navigate = useNavigate();
  const { source, analysis, activeMeta, loading, error: sourceError, refresh } = useDataSource();
  const [overview, setOverview] = useState(null);
  const [series, setSeries] = useState(null);
  const [seriesLoaded, setSeriesLoaded] = useState(false);
  const [seriesError, setSeriesError] = useState('');
  const [seriesRequest, setSeriesRequest] = useState(0);
  const [assistantStatus, setAssistantStatus] = useState(null);

  useEffect(() => {
    let active = true;
    api.getOverview().then(value => { if (active) setOverview(value); }).catch(() => { if (active) setOverview(null); });
    setSeriesLoaded(false);
    setSeriesError('');
    api.getTimeseries({ limit: 24, strict: true })
      .then(value => { if (active) setSeries(value); })
      .catch(error => {
        if (active) {
          setSeries(null);
          setSeriesError(error.message || 'Chart data could not be loaded.');
        }
      })
      .finally(() => { if (active) setSeriesLoaded(true); });
    api.getAssistantStatus().then(value => { if (active) setAssistantStatus(value); }).catch(() => { if (active) setAssistantStatus(null); });
    return () => { active = false; };
  }, [seriesRequest]);

  const uploaded = source !== 'none';
  const localTimezone = uploaded
    ? activeMeta?.local_timezone || activeMeta?.provenance?.local_timezone || activeMeta?.timezone || activeMeta?.provenance?.timezone
    : series?.local_timezone;
  const records = uploaded ? analysis?.records : series?.data;
  const isWeatherSource = activeMeta?.source_kind === 'weather';
  const chartData = useMemo(
    () => buildLocalDayChart(Array.isArray(records) ? records : [], localTimezone),
    [records, localTimezone],
  );
  const weatherChartData = useMemo(() => {
    if (!isWeatherSource || !Array.isArray(records)) return [];
    return records.map(row => {
      const localTime = new Date(row.timestamp).toLocaleTimeString('en-GB', {
        timeZone: localTimezone || 'UTC',
        hour: '2-digit',
        minute: '2-digit',
        hourCycle: 'h23',
      });
      const [hour, minute] = localTime.split(':').map(Number);
      return {
        hour: hour + minute / 60,
        air_temperature_c: row.air_temperature_c ?? null,
        dew_point_c: row.dew_point_c ?? null,
        wind_speed_m_s: row.wind_speed_m_s ?? null,
      };
    }).sort((left, right) => left.hour - right.hour).slice(0, 24);
  }, [records, isWeatherSource, localTimezone]);
  const chartLoading = uploaded ? loading : !seriesLoaded;
  const chartError = sourceError || seriesError;

  const kpis = overview?.dashboard_kpis || {};
  const selectedDataLabel = source === 'opsd-DE'
    ? activeMeta?.provenance?.synthetic
      ? 'Synthetic OPSD-format fixture · Germany-shaped columns'
      : 'OPSD Germany · country-level grid observations'
    : isWeatherSource
    ? `${activeMeta?.name || 'Public weather observations'} · not campus energy data`
    : uploaded
    ? `Uploaded data · origin unverified (${activeMeta?.name || 'user dataset'})`
    : series?.synthetic || series?._data_source === 'saved_or_illustrative'
      ? 'Illustrative synthetic day'
      : 'Synthetic reference case-study data';
  const selectedDataNote = `${selectedDataLabel} · ${localTimezone || 'local time'}`;
  const openAgent = () => navigate('/assistant', { state: { initialPrompt: PLANNING_PROMPT } });

  return (
    <div className="dashboard-page">
      <section className="dashboard-hero">
        <span className="dashboard-chip">● Renewable microgrid · risk-aware control</span>
        <h1>{greeting()}, grid operator</h1>
        <p>Forecast solar and demand, schedule the battery, and hedge price risk with CVaR and DRO, then ask the agent to explain or plan the next 24 hours.</p>
        <Link to="/overview" className="dashboard-story-link" data-tour="dashboard-story-link">
          New here? Watch the 2-minute story
        </Link>
        <div className="dashboard-actions">
          <PrimaryButton onClick={openAgent} data-tour="dashboard-plan-action">Plan tomorrow&apos;s schedule</PrimaryButton>
          <SecondaryButton as={Link} to="/data">Upload energy data</SecondaryButton>
        </div>
      </section>

      <section className="dashboard-kpis" aria-label="Published study key performance indicators" data-tour="dashboard-kpis">
        <article className="surface dashboard-kpi">
          <div className="dashboard-kpi-heading">
            <span>Lowest deployable net cost</span>
            <Link to="/research" className="dashboard-kpi-source" title="Published synthetic study result; not live utility telemetry." aria-label="View published study source">
              <Info size={14} aria-hidden="true" />
            </Link>
          </div>
          <strong>{moneyOrUnavailable(kpis.lowest_deployable_net_cost_usd)}</strong>
          <p>GNN-Transformer MPC · {savingsDescription(kpis)}</p>
        </article>
        <article className="surface dashboard-kpi">
          <div className="dashboard-kpi-heading">
            <span>Battery</span>
            <Link to="/research" className="dashboard-kpi-source" title="Published synthetic study result; not live utility telemetry." aria-label="View published study source">
              <Info size={14} aria-hidden="true" />
            </Link>
          </div>
          <strong>{Number.isFinite(kpis.battery_capacity_kwh) ? `${kpis.battery_capacity_kwh} kWh` : 'Unavailable'}</strong>
          <p>±{kpis.battery_charge_limit_kw ?? 'Unavailable'} kW · SOC kept within {Number.isFinite(kpis.battery_soc_min) ? `${Math.round(kpis.battery_soc_min * 100)}–${Math.round(kpis.battery_soc_max * 100)}%` : 'unavailable'}</p>
        </article>
        <article className="surface dashboard-kpi">
          <div className="dashboard-kpi-heading">
            <span>Peak purchase under stress</span>
            <Link to="/research" className="dashboard-kpi-source" title="Published synthetic study result; not live utility telemetry." aria-label="View published study source">
              <Info size={14} aria-hidden="true" />
            </Link>
          </div>
          <strong>{moneyOrUnavailable(kpis.cvar_peak_purchase_cvar_usd_per_hour, '/h')}</strong>
          <p>CVaR-MPC · <em>{Number.isFinite(kpis.cvar_peak_purchase_reduction_pct) ? `${kpis.cvar_peak_purchase_reduction_pct}% lower` : 'Unavailable'}</em> than {moneyOrUnavailable(kpis.cvar_peak_purchase_zero_action_usd_per_hour, '/h')}</p>
        </article>
        <article className="surface dashboard-kpi">
          <div className="dashboard-kpi-heading">
            <span>Adaptive selector, 71 h stress</span>
            <Link to="/research" className="dashboard-kpi-source" title="Published synthetic study result; not live utility telemetry." aria-label="View published study source">
              <Info size={14} aria-hidden="true" />
            </Link>
          </div>
          <strong>{Number.isFinite(kpis.adaptive_selector_constraint_violations) ? `${kpis.adaptive_selector_constraint_violations} violations` : 'Unavailable'}</strong>
          <p>GNN {kpis.adaptive_selector_routing_pct?.gnn_mpc ?? 'Unavailable'}% · DRO {kpis.adaptive_selector_routing_pct?.dro_mpc ?? 'Unavailable'}% · CVaR {kpis.adaptive_selector_routing_pct?.cvar_mpc ?? 'Unavailable'}%</p>
        </article>
      </section>

      <section className="dashboard-main-grid">
        <article className="surface dashboard-chart-panel" data-tour="dashboard-chart">
          <div className="dashboard-panel-heading">
            <h2>{isWeatherSource ? 'Weather observations over a day' : 'Solar, demand and battery over a day'}</h2>
            <span className="dashboard-source-label">{selectedDataNote}</span>
          </div>
          <div className="dashboard-chart-legend" aria-label="Chart series">
            {isWeatherSource ? (
              <>
                <span>Air temperature (°C)</span><span>Dew point (°C)</span><span>Wind (m/s)</span>
              </>
            ) : (
              <>
                <span><i className="legend-solar" />Solar (kW)</span>
                <span><i className="legend-demand" />Demand (kW)</span>
                <span><i className="legend-soc" />Battery SOC % (right)</span>
              </>
            )}
          </div>
          <div className="dashboard-chart" role="img" aria-label={`${isWeatherSource ? 'Weather observations' : 'Solar generation, electricity demand and battery state of charge'}. ${selectedDataLabel}.`}>
            {chartLoading ? (
              <div className="dashboard-chart-skeleton" role="status" aria-label="Loading chart data">
                <span /><span /><span />
              </div>
            ) : chartError ? (
              <div className="dashboard-chart-error" role="alert">
                <p>{chartError}</p>
                {sourceError ? (
                  <button type="button" className="button-secondary" onClick={() => refresh()}>
                    Retry data source
                  </button>
                ) : (
                  <button type="button" className="button-secondary" onClick={() => setSeriesRequest(value => value + 1)}>
                    Retry chart data
                  </button>
                )}
              </div>
            ) : isWeatherSource && weatherChartData.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={weatherChartData} margin={{ top: 26, right: 4, left: -18, bottom: 0 }}>
                  <CartesianGrid stroke="rgba(255,255,255,.12)" vertical={false} />
                  <XAxis dataKey="hour" type="number" domain={[0, 24]} ticks={CHART_TICKS} tickFormatter={formatDashboardHour} tick={{ fontSize: 11, fill: '#a9b8e6' }} tickLine={false} axisLine={false} />
                  <YAxis yAxisId="weather" stroke="#a9b8e6" tick={{ fontSize: 11, fill: '#a9b8e6' }} tickLine={false} axisLine={false} unit="°C" />
                  <YAxis yAxisId="wind" orientation="right" stroke="#7fefff" tick={{ fontSize: 11, fill: '#7fefff' }} tickLine={false} axisLine={false} unit=" m/s" />
                  <Tooltip
                    contentStyle={{ background: 'rgba(8,18,52,.94)', border: '1px solid rgba(160,200,255,.22)', borderRadius: 10, color: '#f0f5ff' }}
                    labelFormatter={value => `${formatDashboardHour(value)} · ${localTimezone || 'local time'}`}
                  />
                  <Line yAxisId="weather" type="monotone" dataKey="air_temperature_c" name="Air temperature (°C)" stroke="#fb7185" strokeWidth={2.6} dot={false} connectNulls />
                  <Line yAxisId="weather" type="monotone" dataKey="dew_point_c" name="Dew point (°C)" stroke="#fbbf24" strokeWidth={2.2} dot={false} connectNulls />
                  <Line yAxisId="wind" type="monotone" dataKey="wind_speed_m_s" name="Wind (m/s)" stroke="#3ee8ff" strokeWidth={2.2} dot={false} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
            ) : chartData.data.length ? (
              <ResponsiveContainer width="100%" height="100%">
                <ComposedChart data={chartData.data} margin={{ top: 26, right: 4, left: -18, bottom: 0 }}>
                  <defs>
                    <linearGradient id="solarArea" x1="0" y1="0" x2="0" y2="1">
                      <stop offset="0%" stopColor="#fbbf24" stopOpacity=".45" />
                      <stop offset="100%" stopColor="#fbbf24" stopOpacity="0" />
                    </linearGradient>
                  </defs>
                  <CartesianGrid stroke="rgba(255,255,255,.12)" vertical={false} />
                  <XAxis
                    dataKey="hour"
                    type="number"
                    domain={[0, 24]}
                    ticks={CHART_TICKS}
                    tickFormatter={formatDashboardHour}
                    tick={{ fontSize: 11, fill: '#a9b8e6' }}
                    tickLine={false}
                    axisLine={false}
                  />
                  <YAxis yAxisId="power" stroke="#a9b8e6" tick={{ fontSize: 11, fill: '#a9b8e6' }} tickLine={false} axisLine={false} />
                  <YAxis yAxisId="soc" orientation="right" stroke="#7fefff" tick={{ fontSize: 11, fill: '#7fefff' }} tickLine={false} axisLine={false} domain={[0, 100]} ticks={[0, 50, 100]} unit="%" />
                  <Tooltip
                    contentStyle={{ background: 'rgba(8,18,52,.94)', border: '1px solid rgba(160,200,255,.22)', borderRadius: 10, color: '#f0f5ff' }}
                    labelStyle={{ color: '#dce8ff' }}
                    labelFormatter={value => `${formatDashboardHour(value)} · ${localTimezone || 'local time'}`}
                  />
                  <Area yAxisId="power" xAxisId={0} type="monotone" dataKey="solar_kw" name="Solar (kW)" stroke="#fbbf24" strokeWidth={2.6} fill="url(#solarArea)" connectNulls />
                  <Line yAxisId="power" type="monotone" dataKey="demand_kw" name="Demand (kW)" stroke="#fb7185" strokeWidth={2.6} dot={false} connectNulls />
                  <Line yAxisId="soc" type="monotone" dataKey="battery_soc_pct" name="Battery SOC % (right)" stroke="#3ee8ff" strokeWidth={2.6} strokeDasharray="6 4" dot={false} connectNulls />
                </ComposedChart>
              </ResponsiveContainer>
            ) : <p className="dashboard-unavailable">Chart data is unavailable for this source.</p>}
          </div>
          {series?.grid_emissions && (
            <p className="dashboard-source-label">
              Estimated grid-import emissions: {Number(series.grid_emissions.estimated_emissions_kg_co2e).toFixed(2)} kg CO₂e · Bangladesh {series.grid_emissions.year} yearly national average, not real-time · {series.grid_emissions.scope}
            </p>
          )}
        </article>
        <DashboardAgentPanel status={assistantStatus} />
      </section>
    </div>
  );
}
