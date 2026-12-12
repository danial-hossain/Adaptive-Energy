import assert from 'node:assert/strict';
import { readdir, readFile } from 'node:fs/promises';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import test from 'node:test';
import { tours } from './tours.js';

const repoRoot = fileURLToPath(new URL('../../../', import.meta.url));
const sourceRoot = path.join(repoRoot, 'frontend', 'src');

async function sourceFiles(directory) {
  const entries = await readdir(directory, { withFileTypes: true });
  const children = await Promise.all(entries.map(async (entry) => {
    const entryPath = path.join(directory, entry.name);
    if (entry.isDirectory()) return sourceFiles(entryPath);
    return /\.(jsx|js)$/.test(entry.name) ? [entryPath] : [];
  }));
  return children.flat();
}

test('every configured guided tour route exists in App.jsx', async () => {
  const app = await readFile(path.join(sourceRoot, 'App.jsx'), 'utf8');
  for (const route of Object.keys(tours)) {
    if (route === '/') {
      assert.match(app, /<Route\s+index\s+element=\{<OverviewDashboard\s*\/>\}/, 'Dashboard route is the index route');
    } else {
      const pathSegment = route.slice(1);
      assert.ok(
        app.includes(`path="${pathSegment}"`),
        `Tour route ${route} is not registered in App.jsx`,
      );
    }
  }
});

test('every guided-tour target is declared in a page or component source', async () => {
  const files = await sourceFiles(path.join(sourceRoot, 'pages'));
  files.push(...await sourceFiles(path.join(sourceRoot, 'components')));
  const contents = await Promise.all(files.map((file) => readFile(file, 'utf8')));
  const source = contents.join('\n');

  for (const [route, steps] of Object.entries(tours)) {
    assert.ok(steps.length >= 4 && steps.length <= 7, `${route} should have between four and seven steps`);
    for (const step of steps) {
      const escaped = step.target.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const literalAttribute = new RegExp(`data-tour=["']${escaped}["']`);
      const expressionAttribute = new RegExp(`data-tour=\\{[^}]*["']${escaped}["'][^}]*\\}`);
      assert.ok(
        literalAttribute.test(source) || expressionAttribute.test(source),
        `${route} target ${step.target} has no data-tour attribute in a page or component`,
      );
    }
  }

  const assistantTargets = tours['/assistant'].map((step) => step.target);
  assert.deepEqual(assistantTargets, [
    'assistant-input',
    'assistant-example-chips',
    'assistant-tool-call-cards',
    'assistant-approval-area',
    'assistant-trace-id',
  ]);
});
