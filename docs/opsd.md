# Open Power System Data

The optional OPSD source is hourly country-level grid data, not campus data.
The loader defaults to country code `DE` and package version `2020-10-06`.
Its source is the OPSD 60-minute singleindex CSV:

`https://data.open-power-system-data.org/time_series/2020-10-06/time_series_60min_singleindex.csv`

The selected fields are `utc_timestamp`, `DE_load_actual_entsoe_transparency`,
`DE_solar_generation_actual`, and `DE_wind_generation_actual`, all power
measurements in MW. The loader converts these into the existing canonical
demand/generation schema, preserves UTC, and records the source, version,
country, retrieval time, source URL, attribution, transformations, and
SHA-256 in a metadata sidecar. The publisher's SHA-256 is checked before use.
Without explicit bounds, the loader selects the last 30 days available in the
cached package; an explicit end bound is exclusive.

The package does **not** declare one blanket data license. Its legal notice
warns that source-specific upstream rights may apply. Review the
[OPSD terms](https://open-power-system-data.org/terms) and package metadata
before redistributing any actual observations. This repository therefore
does not commit OPSD rows. The small file under `data/samples/opsd/` is a
deterministically generated, explicitly synthetic parser fixture; it is not
an OPSD sample and contains no copied records.

Acquire the full package to the ignored `data/raw/opsd/` directory and inspect
a period:

```powershell
.\.venv\Scripts\python.exe -m src.data.opsd --download --country DE `
  --start 2020-09-01T00:00:00Z --end 2020-10-01T00:00:00Z
```

The fetch uses the existing acquisition helper, enforces the publisher
checksum, and never overwrites an existing file. Do not disable TLS
certificate verification if acquisition fails; repair the local certificate
store or retrieve the official URL with a TLS-validating client, then validate
the exact publisher checksum before import.

The dashboard selector exposes **OPSD Germany · country-level** when the raw
cache exists. The existing descriptive-analysis path is reused. For simulator
inputs, call `prepare_opsd_simulation_data` with an explicit target peak: it
scales country profiles down to the project's hypothetical renewable/grid
limits and pairs them with the existing clearly synthetic tariff scenario.
The resulting replay is a derived simulation, not a campus estimate or a
nation-scale physical simulation.

For tree forecasts, the following command reuses the project chronological
split configuration, train-only source/entity scaling, shared masked target
contract, validation-based model selection, and one held-out evaluation:

```powershell
.\.venv\Scripts\python.exe -m scripts.run_opsd_tree_baselines `
  --start 2020-09-01 --end 2020-10-01
```

The local fixture may be selected explicitly with `--use-synthetic-fixture`;
its outputs remain labelled synthetic. No network access is needed for tests.
