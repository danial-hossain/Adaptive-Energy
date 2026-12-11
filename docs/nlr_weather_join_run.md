# NSRDB from NLR weather-to-simulator run

## Acquisition

- Dataset: NSRDB Himawari 2016-2020 PSM v3, hourly resolution, UTC.
- Point: Dhaka, `POINT(90.41 23.81)`.
- Requested year: 2020, the latest supported year for this product.
- Retrieval time: `2026-12-11T20:50:59.406046+00:00`.
- Credential-free request URL:
  `https://developer.nlr.gov/api/nsrdb/v2/solar/himawari-download.csv?wkt=POINT%2890.41+23.81%29&names=2020&attributes=ghi%2Cdni%2Cdhi%2Cair_temperature%2Cwind_speed&interval=60&utc=true&full_name=Adaptive+Energy+research&affiliation=Research&reason=Research+and+reproducibility&mailing_list=false`
- Raw response SHA-256:
  `7d342777f5d44551040d6fccee3542291d53d955d8481c38d8510c0f71d6f6c2`
- Committed sample: `data/samples/nlr/nsrdb_dhaka_sample.csv`
- Sample range: 168 hourly rows, `2020-01-01T00:00:00Z` through
  `2020-01-07T23:00:00Z`.
- Sample SHA-256:
  `f4069916c2c246b474f39f98ea80d5b5385bac09e4e57622794d62ec53c9e662`
- The provenance sidecar records the public-data origin, UTC coverage,
  GHI/DNI/DHI units (W/m^2), temperature (degC), wind speed (m/s), retrieval and
  transformation details, and the linked license terms. The terms themselves
  were not independently verified; no random seed applies to upstream data.
- The adjacent provenance JSON records the source, product, request parameters
  with key/email omitted, retrieval timestamp, both hashes, attribution, and
  row count. The raw full-year response is not committed.

The Himawari product covers 2016-2020 at the Dhaka point. It is satellite-derived
regional solar-resource data, not a local rooftop sensor or campus measurement.
The existing `NREL_API_KEY` and `NREL_EMAIL` environment-variable names remain
supported; the API migration changes the hostname, not key validity. Neither
credential is stored in the sample or provenance.
The product and API are documented at
[NLR's NSRDB Himawari endpoint](https://developer.nlr.gov/docs/solar/nsrdb/himawari-download/).

## Join and simulator evidence

The committed NSRDB sample was joined on exact UTC hours with a temporary live
NOAA NCEI Global Hourly 2020 file for Dhaka station `41922099999`. The NOAA raw
response SHA-256 was
`ba131dde68d85dda8d4af81cec7a507a5b0ea493157a741b9214ee646b6ce67a`.
All 168 sample hours matched; no timestamps were filled or interpolated.

The joined weather records produced an explicitly assumed 10 kW PV proxy using
`min(capacity, capacity * GHI / 1000)`. That proxy, plus synthetic 180 kW
demand, zero wind, and USD tariffs of 0.12/0.04 per kWh, was loaded through
`prepare_simulation_data` and run in the existing `MicrogridEnvironment` with
`zero_action`. The seven-day replay completed 167 dispatch steps, recorded zero
constraint violations, and calculated USD 3,579.9168 net operating cost under
the configured hypothetical simulator costs. The load, wind, tariffs, PV
capacity, and cost are demonstration assumptions; only the weather input is
from the external NSRDB/NOAA sources.
