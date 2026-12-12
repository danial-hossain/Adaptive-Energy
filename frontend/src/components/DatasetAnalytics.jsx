import React, { useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
} from 'recharts';
import {
  RenewableMix,
  EnergySnapshot,
  BatteryPortrait,
  DemandHeatmap,
  ActionTimeline,
  amount,
} from './EnergyVisuals';

export default function DatasetAnalytics({ analysis, name, mode = '/', countryLevel = false }) {
  const { summary, records } = analysis;
  const [index, setIndex] = useState(0);
  const current = records[Math.min(index, records.length - 1)] || {};
  const series = records.filter((_, i) => i % Math.max(1, Math.ceil(records.length / 1000)) === 0);
  const batteryOnly = mode === '/battery';
  const sourceLabel = countryLevel ? 'PUBLIC COUNTRY-LEVEL DATA' : 'MY UPLOADED DATA';
  const hasBatterySoc = summary.measurements.includes('battery_soc');

  return (
    <div className="space-y-6">
      <section className="overview-heading">
        <div>
          <span className="eyebrow">{sourceLabel} / {summary.quality}</span>
          <h1>
            {batteryOnly
              ? 'Recorded battery charge.'
              : mode === '/explorer'
                ? 'Explore the decisions in your data.'
                : countryLevel
                  ? 'Germany grid profiles, in perspective.'
                  : 'Your energy, in perspective.'}
          </h1>
          <p>{name} · {summary.record_count.toLocaleString()} records · {amount(summary.duration_hours, 'hours')}</p>
        </div>
        <Link to="/data" className="button-secondary">Manage data</Link>
      </section>

      <div className="notice">
        <strong>Descriptive analysis only.</strong>{' '}
        {countryLevel
          ? 'These are published country-level Germany grid records, not campus measurements.'
          : 'These are your uploaded measurements.'}{' '}
        No forecasts, savings, battery capacity, or optimization outcomes are inferred.
      </div>

      {!batteryOnly && (
        <div className="metric-strip surface">
          <div>
            <span>Electricity consumed</span>
            <strong>{amount(summary.energy_kwh.demand_kw, 'kWh')}</strong>
            <small>{amount(summary.covered_hours.demand_kw, 'hours covered')}</small>
          </div>
          <div>
            <span>Peak demand</span>
            <strong>{amount(summary.peak_kw.demand_kw, 'kW')}</strong>
          </div>
          <div>
            <span>Average demand</span>
            <strong>{amount(summary.average_kw.demand_kw, 'kW')}</strong>
            <small>Time-weighted over covered intervals</small>
          </div>
        </div>
      )}

      <div className="inspection-control surface">
        <label htmlFor="uploaded-hour">Inspect a recorded moment</label>
        <input
          id="uploaded-hour"
          type="range"
          min="0"
          max={records.length - 1}
          value={Math.min(index, records.length - 1)}
          onChange={event => setIndex(+event.target.value)}
        />
        <output>{current.timestamp}</output>
      </div>

      <div className="editorial-grid">
        <div className="space-y-6">
          {!batteryOnly && <EnergySnapshot record={current} />}
          {batteryOnly
            ? <ActionTimeline records={records} />
            : (
              <RenewableMix
                solar={summary.energy_kwh.solar_kw}
                wind={summary.energy_kwh.wind_kw}
                ratio={summary.renewable_to_demand_pct}
                period="Across covered intervals; incomplete fields are excluded"
              />
            )}
        </div>
        <BatteryPortrait soc={current.battery_soc} />
      </div>

      {batteryOnly && !hasBatterySoc && (
        <div className="notice">
          No battery charge column is mapped. Add a charge measurement in My Energy Data to inspect it.
          Battery dispatch power is not part of the current upload schema, so no charging action is
          inferred from charge level.
        </div>
      )}

      {batteryOnly && hasBatterySoc && (
        <section className="surface p-6">
          <h2>Recorded battery charge over time</h2>
          <p className="caption">Only supplied state-of-charge observations are shown; no charging action is inferred.</p>
          <div className="h-72 mt-5">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={series}>
                <XAxis
                  dataKey="timestamp"
                  tickFormatter={value => new Date(value).toLocaleDateString('en-GB', { timeZone: 'UTC' })}
                  minTickGap={40}
                  fontSize={11}
                />
                <YAxis domain={[0, 1]} tickFormatter={value => `${Math.round(value * 100)}%`} fontSize={11} />
                <Tooltip
                  labelFormatter={value => `${value} (UTC)`}
                  formatter={value => [`${(Number(value) * 100).toFixed(1)}%`, 'Battery SOC']}
                />
                <Legend />
                <Line
                  dataKey="battery_soc"
                  name="Battery SOC"
                  stroke="#8b5cf6"
                  dot={false}
                  isAnimationActive={false}
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      {mode === '/energy' && <DemandHeatmap records={records} />}

      {!batteryOnly && (
        <section className="surface p-6">
          <h2>Demand &amp; generation over time</h2>
          <p className="caption">
            Power in kW. Missing observations remain gaps. Chart sampled to at most 1,000 points;
            summary uses every record.
          </p>
          <div className="h-72 mt-5">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={series}>
                <XAxis
                  dataKey="timestamp"
                  tickFormatter={value => new Date(value).toLocaleDateString('en-GB', { timeZone: 'UTC' })}
                  minTickGap={40}
                  fontSize={11}
                />
                <YAxis unit=" kW" fontSize={11} />
                <Tooltip labelFormatter={value => `${value} (UTC)`} />
                <Legend />
                {[
                  ['demand_kw', 'Demand', '#1453b8'],
                  ['solar_kw', 'Solar', '#F4B84A'],
                  ['wind_kw', 'Wind', '#67DCE8'],
                ]
                  .filter(([key]) => summary.measurements.includes(key))
                  .map(([key, label, color]) => (
                    <Line
                      key={key}
                      dataKey={key}
                      name={label}
                      stroke={color}
                      dot={false}
                      isAnimationActive={false}
                    />
                  ))}
              </LineChart>
            </ResponsiveContainer>
          </div>
        </section>
      )}

      <details className="advanced">
        <summary>Coverage, missing data &amp; calculation method</summary>
        <div className="py-4 space-y-3 text-sm">
          <p>{summary.start} to {summary.end}</p>
          <p>
            Median sampling interval: {amount(summary.sampling_minutes, 'minutes')}; largest interval:{' '}
            {amount(summary.maximum_interval_hours, 'hours')}.
          </p>
          {summary.warnings.map(warning => <p key={warning}>{warning}</p>)}
          {Object.entries(summary.missing_values).map(([key, count]) => (
            <p key={key}>{key}: {count} missing values</p>
          ))}
        </div>
      </details>
    </div>
  );
}
