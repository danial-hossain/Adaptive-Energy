import { formatTimeLabel } from './formatters.js';

function numericValue(value) {
  if (value === null || value === undefined || value === '') return null;
  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
}

function localHour(label, index) {
  const match = /^(\d{1,2}):(\d{2})/.exec(label);
  if (!match) return index;
  return Number(match[1]) + Number(match[2]) / 60;
}

export function formatDashboardHour(value) {
  const hour = Number(value);
  if (!Number.isFinite(hour)) return '';
  return `${String(Math.max(0, Math.min(24, Math.round(hour)))).padStart(2, '0')}:00`;
}

export function buildLocalDayChart(records, timeZone) {
  const points = records.slice(0, 24).map((row, index) => {
    const label = formatTimeLabel(row.timestamp ?? row.timestamp_utc, index, timeZone);
    const rawSoc = numericValue(row.battery_soc ?? row.battery_soc_after ?? row.soc_end);
    return {
      hour: localHour(label, index),
      label,
      demand_kw: numericValue(row.demand_kw ?? row.campus_demand_kw ?? row.load_kw),
      solar_kw: numericValue(row.solar_kw ?? row.solar_available_kw ?? row.pv_available_kw),
      battery_soc_pct: rawSoc === null ? null : rawSoc <= 1 ? rawSoc * 100 : rawSoc,
    };
  });
  const ordered = points.slice().sort((a, b) => a.hour - b.hour);
  const completeLocalDay = ordered.length === 24
    && new Set(ordered.map(point => Math.floor(point.hour))).size === 24;
  return { data: ordered, completeLocalDay };
}
