import assert from 'node:assert/strict';
import test from 'node:test';
import { fetchTimeseriesWithRetry } from './timeseries.js';

test('retries a failed chart request and returns validated records', async () => {
  let requests = 0;
  const result = await fetchTimeseriesWithRetry('/api/energy/timeseries', {
    retryDelays: [0],
    fetchImpl: async () => {
      requests += 1;
      if (requests === 1) return { ok: false, status: 503 };
      return { ok: true, json: async () => ({ data: [{ solar_kw: 10 }] }) };
    },
  });

  assert.equal(requests, 2);
  assert.equal(result._data_source, 'research_api');
  assert.equal(result.data[0].solar_kw, 10);
});

test('surfaces an error after bounded retries instead of returning empty chart data', async () => {
  let requests = 0;
  await assert.rejects(
    fetchTimeseriesWithRetry('/api/energy/timeseries', {
      retryDelays: [0, 0],
      fetchImpl: async () => {
        requests += 1;
        return { ok: true, json: async () => ({ data: [] }) };
      },
    }),
    /contained no records/,
  );
  assert.equal(requests, 3);
});
