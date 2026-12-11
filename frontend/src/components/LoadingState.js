import React from 'react';

const h = React.createElement;

function SkeletonLine({ className = '' }) {
  return h('div', { className: `loading-sheen ${className}`.trim(), 'aria-hidden': true });
}

export default function LoadingState({ label = 'page' }) {
  return h(
    'div',
    {
      className: 'page-loading-state',
      role: 'status',
      'aria-label': `Loading ${label}`,
      'data-loading-state': 'route',
    },
    h('span', { className: 'sr-only' }, `Loading ${label}...`),
    h(SkeletonLine, { className: 'loading-title' }),
    h(SkeletonLine, { className: 'loading-subtitle' }),
    h(
      'section',
      { className: 'loading-glass-panel loading-hero', 'aria-hidden': true },
      h(SkeletonLine, { className: 'loading-line loading-line-long' }),
      h(SkeletonLine, { className: 'loading-line loading-line-medium' }),
    ),
    h(
      'div',
      { className: 'loading-card-grid', 'aria-hidden': true },
      h('section', { className: 'loading-glass-panel loading-card' }, h(SkeletonLine, { className: 'loading-line' }), h(SkeletonLine, { className: 'loading-card-value' })),
      h('section', { className: 'loading-glass-panel loading-card' }, h(SkeletonLine, { className: 'loading-line' }), h(SkeletonLine, { className: 'loading-card-value' })),
      h('section', { className: 'loading-glass-panel loading-card' }, h(SkeletonLine, { className: 'loading-line' }), h(SkeletonLine, { className: 'loading-card-value' })),
    ),
    h(
      'section',
      { className: 'loading-glass-panel loading-chart', 'aria-hidden': true },
      h(SkeletonLine, { className: 'loading-line loading-line-medium' }),
      h(SkeletonLine, { className: 'loading-chart-area' }),
    ),
  );
}
