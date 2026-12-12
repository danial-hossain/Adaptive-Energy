import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { storyFacts } from './storyFacts.js';

const repoRoot = fileURLToPath(new URL('../../../', import.meta.url));

const jsonValuePaths = {
  forecastGnnMae: ['forecast', 'gnn_transformer_mae_kw', 'value'],
  forecastGnnRmse: ['forecast', 'gnn_transformer_rmse_kw', 'value'],
  forecastPersistenceMae: ['forecast', 'seasonal_persistence_mae_kw', 'value'],
  forecastPersistenceRmse: ['forecast', 'seasonal_persistence_rmse_kw', 'value'],
  cvarPeakNoControl: ['cvar_peak_purchase', 'zero_action_usd_per_hour', 'value'],
  cvarPeakAfter: ['cvar_peak_purchase', 'cvar_usd_per_hour', 'value'],
  cvarReduction: ['cvar_peak_purchase', 'reduction_pct', 'value'],
  adaptiveSteps: ['adaptive_selector', 'trajectory_steps', 'value'],
  adaptiveViolations: ['adaptive_selector', 'constraint_violations', 'value'],
  routeGnn: ['adaptive_selector', 'gnn_mpc_routing_pct', 'value'],
  routeDro: ['adaptive_selector', 'dro_mpc_routing_pct', 'value'],
  routeCvar: ['adaptive_selector', 'cvar_mpc_routing_pct', 'value'],
  testNetCost: ['held_out_test', 'gnn_transformer_mpc_cost_usd', 'value'],
  testPersistenceAdvantage: ['held_out_test', 'gnn_advantage_vs_seasonal_persistence_usd', 'value'],
  ppoAdjustedCost: ['controller_costs', 'ppo_self_consumption_adjusted_net_cost_usd', 'value'],
  priceAwareAdjustedCost: ['controller_costs', 'price_aware_adjusted_net_cost_usd', 'value'],
  batteryCapacity: ['battery', 'capacity_kwh', 'value'],
  batteryChargeLimit: ['battery', 'charge_limit_kw', 'value'],
  batteryDischargeLimit: ['battery', 'discharge_limit_kw', 'value'],
  batterySocMinimum: ['battery', 'soc_min', 'value'],
  batterySocMaximum: ['battery', 'soc_max', 'value'],
  metaEpisodes: ['experiment', 'synthetic_episodes'],
  metaTraining: ['experiment', 'training_episodes'],
  metaHeldout: ['experiment', 'heldout_episodes'],
  metaRegret: ['evaluation', 'strategies', 'meta_knn', 'mean_regret_vs_oracle_best_single_controller_usd'],
  ruleRegret: ['evaluation', 'strategies', 'rule_based_adaptive', 'mean_regret_vs_oracle_best_single_controller_usd'],
  metaViolations: ['evaluation', 'strategies', 'meta_knn', 'total_constraint_violations'],
};

function getPath(value, keys) {
  return keys.reduce((current, key) => current?.[key], value);
}

test('every story fact matches its source artifact', async () => {
  for (const fact of storyFacts) {
    const sourcePath = path.join(repoRoot, fact.source);
    if (fact.source.endsWith('.json')) {
      const selector = jsonValuePaths[fact.id];
      assert.ok(selector, `${fact.id} needs a JSON value selector`);
      const source = JSON.parse(await readFile(sourcePath, 'utf8'));
      assert.equal(getPath(source, selector), fact.value, `${fact.id} differs from ${fact.source}`);
      assert.equal(
        fact.source.includes('meta_selector')
          ? source.experiment.origin
          : getPath(source, selector.slice(0, -1)).synthetic,
        fact.source.includes('meta_selector') ? 'synthetic' : true,
        `${fact.id} must remain labelled synthetic`,
      );
    } else {
      const source = await readFile(sourcePath, 'utf8');
      assert.ok(
        source.includes(String(fact.value)),
        `${fact.id} value is not present in ${fact.source}`,
      );
    }
  }
});
