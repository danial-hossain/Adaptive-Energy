import assert from 'node:assert/strict';
import test from 'node:test';
import { buildLocalDayChart, formatDashboardHour } from './dashboardChart.js';

test('orders a UTC day by local hour and places the solar peak at noon', () => {
  const records = Array.from({ length: 24 }, (_, hour) => ({
    timestamp: new Date(Date.UTC(2026, 0, 1, hour)).toISOString(),
    solar_kw: hour === 6 ? 250 : 0,
    demand_kw: 180,
    battery_soc: 0.5,
  }));
  const chart = buildLocalDayChart(records, 'Asia/Dhaka');
  const peak = chart.data.reduce((best, point) => point.solar_kw > best.solar_kw ? point : best);

  assert.equal(chart.completeLocalDay, true);
  assert.equal(chart.data[0].label, '00:00');
  assert.equal(chart.data[0].hour, 0);
  assert.equal(peak.label, '12:00');
  assert.equal(peak.hour, 12);
  assert.equal(chart.data.at(-1).label, '23:00');
  assert.equal(formatDashboardHour(24), '24:00');
});

test('keeps missing measurements unavailable while building chart points', () => {
  const chart = buildLocalDayChart([{
    timestamp: '2026-01-01T00:00:00Z',
    solar_kw: null,
    demand_kw: undefined,
    battery_soc: null,
  }], 'UTC');

  assert.equal(chart.completeLocalDay, false);
  assert.equal(chart.data[0].solar_kw, null);
  assert.equal(chart.data[0].demand_kw, null);
  assert.equal(chart.data[0].battery_soc_pct, null);
});
