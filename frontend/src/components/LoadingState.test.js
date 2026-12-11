import assert from 'node:assert/strict';
import { readFile } from 'node:fs/promises';
import test from 'node:test';
import React from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import LoadingState from './LoadingState.js';

const readSource = (path) => readFile(new URL(path, import.meta.url), 'utf8');

test('route loading fallback renders the accessible glass skeleton', () => {
  const markup = renderToStaticMarkup(React.createElement(LoadingState));
  assert.match(markup, /role="status"/);
  assert.match(markup, /data-loading-state="route"/);
  assert.match(markup, /class="loading-glass-panel loading-hero"/);
  assert.equal((markup.match(/class="loading-glass-panel loading-card"/g) || []).length, 3);
});

test('route suspense is nested in the layout content below the persistent sidebar', async () => {
  const [layout, app, stylesheet] = await Promise.all([
    readSource('../components/Layout.jsx'),
    readSource('../App.jsx'),
    readSource('../index.css'),
  ]);
  const sidebar = layout.indexOf('<Sidebar');
  const main = layout.indexOf('<main>');
  const suspense = layout.indexOf('<Suspense fallback={<LoadingState />}>');
  const routeContent = layout.indexOf('<SourceBoundary />', suspense);

  assert.ok(sidebar >= 0 && sidebar < main);
  assert.ok(main >= 0 && main < suspense && suspense < routeContent);
  assert.doesNotMatch(app, /<Suspense/);
  assert.match(stylesheet, /\.loading-glass-panel\s*\{[^}]*background:\s*rgba\(8,18,52,\.40\)/s);
  assert.match(stylesheet, /prefers-reduced-motion:\s*reduce[\s\S]*?\.loading-sheen::after\s*\{\s*animation:\s*none/);
});

test('theme and assistant surfaces stay dark with high-contrast glass styling', async () => {
  const [index, sidebar, stylesheet] = await Promise.all([
    readFile(new URL('../../index.html', import.meta.url), 'utf8'),
    readSource('../components/Sidebar.jsx'),
    readSource('../index.css'),
  ]);
  assert.match(index, /document\.documentElement\.classList\.add\('dark'\)/);
  assert.match(index, /rel="preload" as="image" href="\/backgrounds\/dusk-grid-background-wide\.png"/);
  assert.doesNotMatch(index, /bg-slate-50/);
  assert.doesNotMatch(sidebar, /theme-toggle|Switch to light theme/);
  assert.doesNotMatch(stylesheet, /\.light\b/);
  assert.match(stylesheet, /\.agent-chat-user\s*\{[^}]*background:\s*#1051b9[^}]*color:\s*#fff/s);
  assert.match(stylesheet, /\.agent-chat-assistant\s*\{[^}]*background:\s*rgba\(255,255,255,\.07\)/s);
  assert.match(stylesheet, /\.question-chip\s*\{[^}]*background:\s*rgba\(8,18,52,\.4\)/s);
});
