const RETRY_DELAYS = [2000, 5000];

export async function fetchTimeseriesWithRetry(
  url,
  { fetchImpl = fetch, retryDelays = RETRY_DELAYS, timeoutMs = 90000 } = {},
) {
  let lastError;
  for (let attempt = 0; attempt <= retryDelays.length; attempt += 1) {
    const controller = new AbortController();
    const timeout = setTimeout(() => controller.abort(), timeoutMs);
    try {
      const response = await fetchImpl(url, { signal: controller.signal });
      if (!response.ok) throw new Error(`Chart data request failed (${response.status}).`);
      const result = await response.json();
      if (!Array.isArray(result?.data) || result.data.length === 0) {
        throw new Error('Chart data response contained no records.');
      }
      return { ...result, _data_source: 'research_api' };
    } catch (error) {
      lastError = error.name === 'AbortError'
        ? new Error('The chart request timed out. The hosted service may still be waking up.')
        : error;
      if (attempt < retryDelays.length) {
        await new Promise(resolve => setTimeout(resolve, retryDelays[attempt]));
      }
    } finally {
      clearTimeout(timeout);
    }
  }
  throw lastError || new Error('Chart data is unavailable.');
}
