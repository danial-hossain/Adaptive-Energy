import React from 'react';
import { Link } from 'react-router-dom';
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

function localLabel(timestamp, timeZone) {
  return new Date(timestamp).toLocaleString('en-GB', {
    timeZone: timeZone || 'UTC',
    dateStyle: 'short',
    timeStyle: 'short',
  });
}

export default function WeatherDatasetAnalytics({ analysis, name, timeZone }) {
  const { records = [], summary = {} } = analysis;
  const sample = records.filter((_, index) => index % Math.max(1, Math.ceil(records.length / 1000)) === 0);
  return (
    <div className="space-y-6">
      <section className="overview-heading">
        <div>
          <span className="eyebrow">PUBLIC WEATHER OBSERVATIONS / DHAKA</span>
          <h1>Weather at the station.</h1>
          <p>{name} · {summary.record_count || records.length} hourly records · displayed in {timeZone || 'UTC'}</p>
        </div>
        <Link to="/data" className="button-secondary">Manage data sources</Link>
      </section>
      <div className="notice">
        <strong>Weather data only.</strong> Station readings are not campus demand, solar production, or equipment telemetry. No power, generation, or savings are inferred.
      </div>
      <section className="surface p-6">
        <h2>Temperature and wind by local hour</h2>
        <p className="caption">Source timestamps are UTC; labels are converted to {timeZone || 'UTC'}.</p>
        <div className="h-72 mt-5">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={sample}>
              <CartesianGrid strokeDasharray="3 3" />
              <XAxis dataKey="timestamp" tickFormatter={value => localLabel(value, timeZone)} minTickGap={45} />
              <YAxis yAxisId="temperature" unit=" °C" />
              <YAxis yAxisId="wind" orientation="right" unit=" m/s" />
              <Tooltip labelFormatter={value => localLabel(value, timeZone)} />
              <Line yAxisId="temperature" dataKey="air_temperature_c" name="Air temperature" stroke="#fb7185" dot={false} connectNulls />
              <Line yAxisId="temperature" dataKey="dew_point_c" name="Dew point" stroke="#fbbf24" dot={false} connectNulls />
              <Line yAxisId="wind" dataKey="wind_speed_m_s" name="Wind speed" stroke="#3ee8ff" dot={false} connectNulls />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </section>
      <details className="advanced">
        <summary>Source, coverage and limitations</summary>
        <div className="py-4 space-y-3 text-sm">
          <p>{summary.start} to {summary.end}</p>
          <p>Sky-cover values are retained as source-native codes and are not converted to fractions.</p>
          <p>Source provenance and station attribution are available on the Docs page.</p>
        </div>
      </details>
    </div>
  );
}
