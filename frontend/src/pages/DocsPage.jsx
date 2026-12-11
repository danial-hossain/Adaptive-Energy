import React, { useEffect, useMemo, useState } from 'react';
import { ExternalLink, FileText } from 'lucide-react';
import { api } from '../api/client';

const DEMO_VIDEO_URL = 'https://example.invalid/adaptive-energy-brain-demo-video';
const GITHUB_URL = 'https://github.com/danial-hossain/Adaptive-Energy';
const GITHUB_SOURCE_URL = `${GITHUB_URL}/blob/master`;
const SWAGGER_URL = 'http://localhost:8001/docs';

const COST_FIELDS = {
  gnn_transformer_mpc_compound_adverse_usd: 'GNN-Transformer MPC · compound adverse',
  seasonal_persistence_mpc_compound_adverse_usd: 'Seasonal persistence MPC · compound adverse',
  price_aware_adjusted_net_cost_usd: 'Price-aware · secondary economic metric',
  price_aware_discrete_adjusted_net_cost_usd: 'Discrete price-aware · secondary metric',
  zero_action_adjusted_net_cost_usd: 'Zero-action · secondary economic metric',
  ppo_self_consumption_adjusted_net_cost_usd: 'PPO/self-consumption · secondary metric',
  oracle_adjusted_net_cost_usd: 'Oracle adjusted cost',
  zero_action_net_cost_usd: 'Zero-action · compound-stress development slice',
  gnn_transformer_mpc_net_cost_usd: 'GNN-Transformer MPC · compound-stress development slice',
  adaptive_selector_net_cost_usd: 'Adaptive selector · compound-stress development slice',
  adaptive_selector_savings_vs_zero_action_usd: 'Adaptive selector savings · compound-stress development slice',
  gnn_transformer_mpc_cost_usd: 'GNN-Transformer MPC · held-out test',
  gnn_advantage_vs_seasonal_persistence_usd: 'GNN advantage vs seasonal persistence · held-out test',
  gnn_battery_throughput_kwh: 'GNN-Transformer battery throughput · held-out test',
  capacity_kwh: 'Battery nominal capacity',
  charge_limit_kw: 'Battery charge power limit',
  discharge_limit_kw: 'Battery discharge power limit',
  soc_min: 'Battery minimum SOC',
  soc_max: 'Battery maximum SOC',
  zero_action_usd_per_hour: 'Zero-action peak purchase',
  cvar_usd_per_hour: 'CVaR-MPC peak purchase',
  reduction_pct: 'CVaR peak-purchase reduction',
  trajectory_steps: 'Adaptive selector trajectory length',
  gnn_mpc_routing_pct: 'Adaptive selector GNN-MPC routing share',
  dro_mpc_routing_pct: 'Adaptive selector DRO-MPC routing share',
  cvar_mpc_routing_pct: 'Adaptive selector CVaR-MPC routing share',
  constraint_violations: 'Adaptive selector constraint violations',
  test_windows: 'Forecast held-out test windows',
  valid_target_observations: 'Forecast valid target observations',
  gnn_transformer_mae_kw: 'GNN-Transformer held-out MAE',
  gnn_transformer_rmse_kw: 'GNN-Transformer held-out RMSE',
  seasonal_persistence_mae_kw: 'Seasonal persistence held-out MAE',
  seasonal_persistence_rmse_kw: 'Seasonal persistence held-out RMSE',
};

function titleFromKey(key) {
  return key.replaceAll('_', ' ').replace(/\b\w/g, character => character.toUpperCase());
}

function collectPublishedRows(summary) {
  const rows = [];
  function visit(value, path = []) {
    if (!value || typeof value !== 'object' || Array.isArray(value)) return;
    if (typeof value.source === 'string' && Object.hasOwn(value, 'value')) {
      const field = path[path.length - 1];
      rows.push({
        label: COST_FIELDS[field] || titleFromKey(field),
        value: value.verbatim || value.note || (value.value === null ? 'Not stated in cited report' : String(value.value)),
        source: value.source,
        synthetic: value.synthetic === true,
      });
      return;
    }
    for (const [key, child] of Object.entries(value)) visit(child, [...path, key]);
  }
  visit(summary);
  return rows;
}

function sourceUrl(source) {
  const path = source.split('#', 1)[0];
  return `${GITHUB_SOURCE_URL}/${path}`;
}

function StatusValue({ value, available = 'Available', unavailable = 'Not verified' }) {
  return <span className={value ? 'docs-status docs-status-available' : 'docs-status'}>{value ? available : unavailable}</span>;
}

export default function DocsPage() {
  const [research, setResearch] = useState(null);
  const [assistantStatus, setAssistantStatus] = useState(null);
  const [loadError, setLoadError] = useState(false);

  useEffect(() => {
    let active = true;
    Promise.allSettled([api.getResearchResults(), api.getAssistantStatus()]).then(([researchResult, statusResult]) => {
      if (!active) return;
      if (researchResult.status === 'fulfilled') setResearch(researchResult.value);
      if (statusResult.status === 'fulfilled') setAssistantStatus(statusResult.value);
      if (researchResult.status === 'rejected' && statusResult.status === 'rejected') setLoadError(true);
    });
    return () => { active = false; };
  }, []);

  const summary = research?._data_source === 'research_api'
    && research.source === 'results/published/study_summary.json'
    ? research.published_study_summary
    : null;
  const resultRows = useMemo(() => collectPublishedRows(summary), [summary]);
  const tools = assistantStatus?.mcp_server?.tools || [];

  return (
    <div className="docs-page">
      <header className="docs-hero">
        <span className="docs-eyebrow"><FileText size={14} aria-hidden="true" /> PROJECT DOCUMENTATION</span>
        <h1>Adaptive Energy Brain</h1>
        <p>A research prototype for forecasting, battery dispatch, and risk-aware microgrid studies. Published results are synthetic case-study evidence, not measurements or predictions for a user's site.</p>
        <div className="docs-links">
          <a href={GITHUB_URL} target="_blank" rel="noreferrer">GitHub <ExternalLink size={14} aria-hidden="true" /></a>
          <a href={SWAGGER_URL} target="_blank" rel="noreferrer">Local Swagger <ExternalLink size={14} aria-hidden="true" /></a>
          <a href={DEMO_VIDEO_URL} target="_blank" rel="noreferrer">Demo video (placeholder) <ExternalLink size={14} aria-hidden="true" /></a>
        </div>
      </header>

      <section className="docs-section surface">
        <h2>Problem and approach</h2>
        <p>Variable demand, renewable generation, storage constraints, and uncertain prices make energy scheduling a coupled forecasting and control problem. This repository brings validated data preparation, forecasting models, the existing microgrid simulator, controller comparisons, and risk analysis into one inspectable workflow.</p>
        <p>The application is a research prototype. It does not dispatch real equipment, and its synthetic results must not be interpreted as site-specific savings.</p>
      </section>

      <section className="docs-section surface">
        <h2>Architecture</h2>
        <div className="docs-architecture" aria-label="System architecture overview">
          <div><strong>React + Vite</strong><span>Dashboard, uploads, AI Agent UI</span></div>
          <div><strong>Dashboard API / FastAPI</strong><span>Shared data access, chat, approval, Swagger</span></div>
          <div><strong>Assistant stack</strong><span>Ollama or optional Gemini · PydanticAI · MCP</span></div>
          <div><strong>Research core</strong><span>Data pipeline · GNN-Transformer · existing simulator/controllers</span></div>
          <div><strong>Retrieval and automation</strong><span>ChromaDB/BM25 · Prefect · n8n examples · DuckDB/Parquet</span></div>
        </div>
      </section>

      <section className="docs-section surface">
        <h2>Data provenance</h2>
        <div className="docs-columns">
          <article><h3>Synthetic research data</h3><p>Built-in demonstration and study values are synthetic or simulated and are labelled as such. The reported research studies use different horizons; their costs are not a single combined controller ranking.</p></article>
          <article><h3>User uploads</h3><p>CSV, XLSX, and JSON uploads pass through the existing validation and analysis path. Uploaded origin is not independently verified, and uploaded data does not silently replace published research results.</p></article>
          <article><h3>OPSD public data</h3><p>OPSD country-level data ingestion is planned for the next implementation phase; it is not presented here as an active data source until the loader, provenance record, offline sample, and tests are in place.</p></article>
        </div>
      </section>

      <section className="docs-section surface">
        <h2>Models and methods</h2>
        <div className="docs-columns">
          <article><h3>Forecasting</h3><p>Part 5 implements the GNN-Transformer forecasting pipeline and masked-target evaluation. The same chronological split contract is used for XGBoost and RandomForest baselines; model selection uses validation data.</p></article>
          <article><h3>Dispatch and risk</h3><p>MPC uses the existing physical simulator and controller interfaces. CVaR and DRO controllers model risk and uncertainty; the adaptive selector routes among existing policies with physical safeguards.</p></article>
          <article><h3>Reinforcement learning</h3><p>PPO remains research-only in this checkout. No deployable trained PPO policy is claimed; local checkpoint availability is incomplete.</p></article>
        </div>
      </section>

      <section className="docs-section surface">
        <h2>Assistant and MCP tools</h2>
        <div className="docs-provider-grid">
          <article><h3>Local Ollama</h3><p>Installed: {assistantStatus?.providers?.ollama?.models?.join(', ') || 'not reported'}<br />Configured: {assistantStatus?.providers?.ollama?.model || 'not reported'}</p><StatusValue value={assistantStatus?.providers?.ollama?.available} unavailable="Local runtime unavailable" /></article>
          <article><h3>Gemini</h3><p>{assistantStatus?.providers?.gemini?.model || 'Optional cloud provider'}</p><StatusValue value={assistantStatus?.providers?.gemini?.available} available="Configured" unavailable="Not configured" /></article>
          <article><h3>MCP server</h3><p>{assistantStatus?.mcp_server?.tool_count ?? '—'} registered tools · simulation requires approval.</p><StatusValue value={assistantStatus?.mcp_server?.available} unavailable="Tool definitions unavailable" /></article>
          <article><h3>RAG</h3><p>Contextual retrieval uses ChromaDB when installed, with lexical BM25 fallback. Sentence Transformers and all-MiniLM-L6-v2 embeddings are optional local components.</p><a href={`${GITHUB_SOURCE_URL}/docs/claims_verification.md`}>See verification status</a></article>
        </div>
        <h3 className="docs-subheading">Registered MCP tool definitions</h3>
        {tools.length ? (
          <ul className="docs-tool-list">{tools.map(tool => <li key={tool.name}><code>{tool.name}</code><span>{tool.description}</span></li>)}</ul>
        ) : <p className="docs-note">The MCP status endpoint has not provided the live tool list.</p>}
      </section>

      <section className="docs-section surface">
        <h2>Published study results</h2>
        <p>Values below are loaded from <code>results/published/study_summary.json</code>. Each row links to its cited report. A “synthetic” label identifies the evidence type, not a measured campus result.</p>
        {resultRows.length ? (
          <div className="docs-table-wrap">
            <table className="docs-results-table">
              <thead><tr><th>Measure</th><th>Published value</th><th>Source</th><th>Data type</th></tr></thead>
              <tbody>{resultRows.map((row, index) => (
                <tr key={`${row.source}-${index}`}>
                  <th scope="row">{row.label}</th>
                  <td>{row.value}</td>
                  <td><a href={sourceUrl(row.source)} target="_blank" rel="noreferrer"><code>{row.source}</code></a></td>
                  <td>{row.synthetic ? 'Synthetic' : 'Unspecified'}</td>
                </tr>
              ))}</tbody>
            </table>
          </div>
        ) : <p className="docs-note" role="status">{loadError ? 'The published study summary could not be loaded.' : 'Published results are unavailable until the research API serves the cited summary.'}</p>}
        <p className="docs-caveat">Held-out aggregate forecast metrics report lower MAE and RMSE for seasonal persistence than for the GNN-Transformer. See the cited Part 5.10 report; do not infer per-horizon results from aggregate values.</p>
      </section>

      <section className="docs-section surface">
        <h2>Limitations and future work</h2>
        <ul className="docs-limitations">
          <li>Study values are synthetic reports; full Colab split, checkpoint, and benchmark artifacts are absent from this checkout.</li>
          <li>Forecast and controller outcomes are not guarantees for a user's site or evidence of real equipment control.</li>
          <li>OPSD integration is pending; public grid data must remain clearly distinguished from campus measurements.</li>
          <li>Gemini requires a server-side key; cloud calls are optional. Real embedding-model ingestion and hosted deployment are not claimed here.</li>
          <li>PPO, real-time deployment, and safety-critical grid integration remain research or future work.</li>
        </ul>
      </section>

      <section className="docs-section surface docs-run">
        <h2>Run the project</h2>
        <p>Follow the versioned local setup and startup commands in the repository README. The Swagger link points to the local FastAPI service, which must be running on port 8001.</p>
        <div className="docs-links">
          <a href={`${GITHUB_URL}#local-setup`} target="_blank" rel="noreferrer">Local setup instructions <ExternalLink size={14} aria-hidden="true" /></a>
          <a href={SWAGGER_URL} target="_blank" rel="noreferrer">Open local Swagger <ExternalLink size={14} aria-hidden="true" /></a>
          <a href={`${GITHUB_SOURCE_URL}/docs/claims_verification.md`} target="_blank" rel="noreferrer">Claims verification <ExternalLink size={14} aria-hidden="true" /></a>
        </div>
      </section>
    </div>
  );
}
