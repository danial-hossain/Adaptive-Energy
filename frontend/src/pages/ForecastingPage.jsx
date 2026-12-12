import React, { useState, useEffect } from 'react';
import {
  TrendingUp,
  Network,
  Layers,
  CheckCircle2,
  AlertCircle,
  Sparkles,
} from 'lucide-react';
import { api } from '../api/client';
import MetricCard from '../components/MetricCard';
import { PageHeader } from '../components/DesignSystem';
import { formatNumber } from '../utils/formatters';
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  Tooltip,
  Legend,
  CartesianGrid,
} from 'recharts';

export default function ForecastingPage() {
  const [metrics, setMetrics] = useState(null);
  const [selectedNode, setSelectedNode] = useState('PV01');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    async function loadMetrics() {
      try {
        const res = await api.getForecastMetrics();
        setMetrics(res);
      } catch (err) {
        console.error('Failed to load forecast metrics:', err);
      } finally {
        setLoading(false);
      }
    }
    loadMetrics();
  }, []);

  if (loading || !metrics) {
    return (
      <div className="space-y-6">
        <PageHeader title="Forecast" subtitle="Review documented model metrics and an illustrative forecast trajectory." />
        <div className="flex items-center justify-center min-h-[400px]">
          <div className="w-8 h-8 border-3 border-cyan-300 border-t-transparent rounded-full animate-spin" />
        </div>
      </div>
    );
  }

  const test = metrics.held_out_test_performance || {};
  const gnn = test.gnn_transformer || {};
  const seasonal = test.seasonal_persistence || {};
  const displayMetric = (value) => Number.isFinite(value) ? `${formatNumber(value, 2)} kW` : 'Unavailable';

  // Sample 48-hour trajectory: 24h history + 24h forecast
  const sampleForecast = [];
  for (let i = 0; i < 48; i++) {
    const isHistory = i < 24;
    const hour = i % 24;
    let actual = 0;
    let predicted = null;

    if (selectedNode === 'PV01') {
      const pvPattern = hour >= 6 && hour <= 17 ? Math.sin(((hour - 6) / 11) * Math.PI) * 220 : 0;
      actual = Math.round(pvPattern + (Math.random() * 15 - 7));
      if (!isHistory) {
        predicted = Math.round(pvPattern + (Math.random() * 10 - 5));
      }
    } else {
      const demandPattern = 50 + Math.sin(hour / 4) * 25;
      actual = Math.round(demandPattern + (Math.random() * 6 - 3));
      if (!isHistory) {
        predicted = Math.round(demandPattern + (Math.random() * 4 - 2));
      }
    }

    sampleForecast.push({
      step: i - 23,
      label: i < 24 ? `t-${24 - i}h` : `t+${i - 23}h`,
      actual: Math.max(0, actual),
      predicted: predicted !== null ? Math.max(0, predicted) : null,
      isHistory,
    });
  }

  return (
    <div className="space-y-6">
      <PageHeader title="Forecast" subtitle="Review documented model metrics and an illustrative forecast trajectory." />
      {/* 1. Header & Plain-English Explainer Banner */}
      <div className="bg-blue-500/10 border border-blue-500/20 rounded-3xl p-5 text-xs text-blue-900 dark:text-blue-200 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div className="flex items-start gap-3">
          <div className="p-2 rounded-xl bg-blue-500/20 text-blue-600 dark:text-blue-400 shrink-0">
            <Sparkles className="w-4 h-4" />
          </div>
          <div>
            <span className="font-bold text-sm block text-blue-950 dark:text-blue-100">
              Plan ahead with energy forecasts
            </span>
            <p className="mt-0.5 text-blue-800 dark:text-blue-300 leading-relaxed max-w-2xl">
              Explore how site demand and renewable generation may change over the next 24 hours. The chart below is an illustrative example.
            </p>
          </div>
        </div>
        <div className="shrink-0 flex items-center gap-2 px-3 py-1.5 rounded-xl bg-white/60 dark:bg-slate-900/60 border border-blue-500/30 text-[11px] font-semibold text-blue-700 dark:text-blue-300">
          <span>Evaluation: {metrics.evaluation_partition || 'Unavailable'}</span>
        </div>
      </div>

      {/* 2. Four Two-Layer Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4" data-tour="forecast-metrics">
        <MetricCard
          title="GNN-Transformer RMSE"
          technicalTitle="Held-out test RMSE"
          value={displayMetric(gnn.rmse)}
          unit=""
          subtext="Aggregate held-out test"
          icon={TrendingUp}
          color="blue"
          tooltipData={{
            what: 'Root mean squared error reported for the GNN-Transformer on the held-out test partition.',
            why: 'This aggregate test score is reported separately from validation-based model selection.',
            how: 'Lower values indicate smaller squared forecast errors.',
            technical: 'RMSE is measured in kW using the documented masked-target evaluation.',
          }}
        />

        <MetricCard
          title="Seasonal persistence RMSE"
          technicalTitle="Held-out test baseline"
          value={displayMetric(seasonal.rmse)}
          unit=""
          subtext="Lower RMSE is better"
          icon={TrendingUp}
          color="cyan"
          tooltipData={{
            what: 'Root mean squared error for seasonal persistence on the same held-out test partition.',
            why: 'It is the reference baseline for the reported GNN forecast metrics.',
            how: 'The same masked-target metric is used for both methods.',
            technical: 'RMSE is measured in kW.',
          }}
        />

        <MetricCard
          title="GNN-Transformer MAE"
          technicalTitle="Held-out test MAE"
          value={displayMetric(gnn.mae)}
          unit=""
          subtext="Aggregate held-out test"
          icon={Network}
          color="cyan"
          tooltipData={{
            what: 'Mean absolute error for the GNN-Transformer on the held-out test partition.',
            why: 'This is a test result, not a validation or model-selection score.',
            how: 'Lower values indicate smaller absolute forecast errors.',
            technical: 'MAE is measured in kW using the documented masked-target evaluation.',
          }}
        />

        <MetricCard
          title="Seasonal persistence MAE"
          technicalTitle="Held-out test baseline"
          value={displayMetric(seasonal.mae)}
          unit=""
          subtext="Lower MAE is better"
          icon={Layers}
          color="amber"
          tooltipData={{
            what: 'Mean absolute error for seasonal persistence on the same held-out test partition.',
            why: 'It is the reference baseline for the reported GNN forecast metrics.',
            how: 'The same masked-target metric is used for both methods.',
            technical: 'MAE is measured in kW.',
          }}
        />
      </div>

      {/* 3. Interactive Forecast Inspector */}
      <div className="bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200/80 dark:border-slate-800/80 rounded-3xl p-6 shadow-sm space-y-4" data-tour="forecast-inspector">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-slate-100 dark:border-slate-800/80">
          <div>
            <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100">
              24-Hour Lookback Context & 24-Hour Lookahead Trajectory
            </h3>
            <p className="text-xs text-slate-400 mt-0.5">
              Illustrative synthetic example only; not a saved forecast or measured ground truth.
            </p>
          </div>

          <div className="flex items-center gap-2">
            <span className="text-xs text-slate-500 font-medium">Select Asset:</span>
            <select
              data-tour="forecast-asset-select"
              value={selectedNode}
              onChange={(e) => setSelectedNode(e.target.value)}
              className="bg-slate-50 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 rounded-xl px-3 py-1.5 text-xs font-semibold text-slate-800 dark:text-slate-200 focus:outline-hidden focus:ring-2 focus:ring-blue-500"
            >
              <option value="PV01">Solar PV Array (PV01 - 300 kW)</option>
              <option value="B01">Administration Facility (B01)</option>
              <option value="B02">Science Laboratories (B02)</option>
              <option value="B03">Reference building B03 (B03)</option>
              <option value="B04">Student Residences (B04)</option>
              <option value="B05">Sports & Recreation (B05)</option>
            </select>
          </div>
        </div>

        <div className="h-72 w-full" data-tour="forecast-chart">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={sampleForecast} margin={{ top: 10, right: 10, left: 0, bottom: 0 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#94a3b8" opacity={0.15} />
              <XAxis dataKey="label" stroke="#94a3b8" fontSize={10} interval={3} tickLine={false} />
              <YAxis stroke="#94a3b8" fontSize={11} tickLine={false} unit=" kW" />
              <Tooltip formatter={(val, name) => [`${val} kW`, name]} />
              <Legend iconType="circle" wrapperStyle={{ fontSize: 12, paddingTop: 8 }} />
              <Line type="monotone" dataKey="actual" name="Synthetic illustrative profile (kW)" stroke="#3b82f6" strokeWidth={2} dot={false} />
              <Line type="monotone" dataKey="predicted" name="Illustrative curve (kW)" stroke="#1051b9" strokeWidth={2.5} strokeDasharray="4 4" dot={false} />
            </LineChart>
          </ResponsiveContainer>
        </div>

        <div className="flex justify-between items-center text-xs text-slate-400 pt-2 border-t border-slate-100 dark:border-slate-800">
          <span>Lookback: 24h Historical Sliding Window</span>
          <span className="font-semibold text-blue-600 dark:text-blue-400">Decision Time t0 (Forecast Issue Boundary)</span>
          <span>Forecast Horizon: 24h Direct Head</span>
        </div>
      </div>

      {/* 4. Tree-baseline ranking and model transparency */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200/80 dark:border-slate-800/80 rounded-3xl p-6 shadow-sm space-y-3">
          <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100">
            RandomForest and XGBoost baseline ranking
          </h3>
          <p className="text-xs text-slate-500 dark:text-slate-400">
            {metrics.tree_baselines?.synthetic
              ? 'Synthetic experiment; scores are not comparable to the separate GNN-Transformer held-out test.'
              : metrics.tree_baselines
                ? 'Ranked on the saved tree-baseline test results; selection used validation only.'
                : 'No saved tree-baseline experiment is available.'}
          </p>
          {metrics.tree_baselines?.ranking?.length > 0 && <div className="overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead><tr><th className="py-2">Rank</th><th>Model</th><th>Test RMSE</th><th>Test MAE</th></tr></thead>
              <tbody>{metrics.tree_baselines.ranking.map((item) => <tr key={item.model} className="border-t border-slate-200 dark:border-slate-700">
                <td className="py-2">{item.rank}</td><td>{item.model}</td>
                <td>{displayMetric(item.test_rmse_kw)}</td><td>{displayMetric(item.test_mae_kw)}</td>
              </tr>)}</tbody>
            </table>
            <p className="caption mt-3">Train fit → validation selection → one held-out test evaluation. {metrics.tree_baselines.test_used_for_selection ? 'WARNING: test data was used for selection.' : 'Test data was not used for selection.'}</p>
          </div>}
        </div>

        {/* Scientific Disclosure & Architecture Insights */}
        <div className="bg-white/90 dark:bg-slate-900/90 backdrop-blur-md border border-slate-200/80 dark:border-slate-800/80 rounded-3xl p-6 shadow-sm space-y-4">
          <h3 className="font-bold text-sm text-slate-900 dark:text-slate-100">
            Model Specifications & Scientific Transparency
          </h3>

          <div className="space-y-3 text-xs">
            <div className="p-3 rounded-2xl bg-blue-50/60 dark:bg-blue-950/20 border border-blue-200/60 dark:border-blue-800/40 space-y-1">
              <div className="font-bold text-blue-800 dark:text-blue-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-blue-500" />
                <span>Masked Target Loss Function</span>
              </div>
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                Slack bus node (BUS01) has zero generation and zero load. It is excluded from the loss calculation via element-wise boolean masking, preventing unmonitored bus nodes from degrading model training.
              </p>
            </div>

            <div className="p-3 rounded-2xl bg-blue-50/60 dark:bg-blue-950/20 border border-blue-200/60 dark:border-blue-800/40 space-y-1">
              <div className="font-bold text-blue-800 dark:text-blue-300 flex items-center gap-1.5">
                <CheckCircle2 className="w-4 h-4 text-blue-500" />
                <span>Direct Multi-Horizon Head</span>
              </div>
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                Emits all 24 horizon steps simultaneously from the final temporal embedding ($h=24$). Eliminates autoregressive error accumulation and supports high-speed GPU/CPU inference.
              </p>
            </div>

            <div className="p-3 rounded-2xl bg-amber-50/60 dark:bg-amber-950/20 border border-amber-200/60 dark:border-amber-800/40 space-y-1">
              <div className="font-bold text-amber-800 dark:text-amber-300 flex items-center gap-1.5">
                <AlertCircle className="w-4 h-4 text-amber-500" />
                <span>Forecast accuracy and energy savings</span>
              </div>
              <p className="text-slate-600 dark:text-slate-300 leading-relaxed">
                On the aggregate held-out test, seasonal persistence has lower MAE and RMSE than the GNN-Transformer. Short-horizon validation results in other reports are separate and do not change this test finding.
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
