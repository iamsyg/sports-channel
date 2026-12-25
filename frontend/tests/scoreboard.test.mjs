import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { createElement } from 'react';
import { renderToStaticMarkup } from 'react-dom/server';
import { build } from 'esbuild';

const require = createRequire(import.meta.url);
const { QueryClient, QueryClientProvider } = require('@tanstack/react-query');
const { MemoryRouter, Route, Routes } = require('react-router-dom');
const compiled = await build({
  entryPoints: ['src/pages/MatchDetailPage.tsx'],
  bundle: true,
  packages: 'external',
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  define: { 'import.meta.env': '{}' },
  write: false,
});
const loaded = { exports: {} };
new Function('require', 'module', 'exports', compiled.outputFiles[0].text)(
  require,
  loaded,
  loaded.exports,
);
const { MatchDetailPage } = loaded.exports;

test('renders persisted innings scores including zero balls and current innings', () => {
  const client = new QueryClient({
    defaultOptions: { queries: { retry: false, refetchOnMount: false } },
  });
  client.setQueryData(['match', 'match-1'], {
    id: 'match-1',
    title: 'Final T20',
    team_a: 'North',
    team_b: 'South',
    status: 'live',
    overs_per_innings: 20,
    current_innings_number: 2,
  });
  client.setQueryData(['match', 'match-1', 'balls', 0], { balls: [] });
  client.setQueryData(['match', 'match-1', 'scoreboard'], {
    match_id: 'match-1',
    current_innings_number: 2,
    innings: [
      {
        innings_number: 1,
        batting_team: 'North',
        runs: 3,
        batter_runs: 3,
        extras: 0,
        wickets: 1,
        legal_balls: 8,
        recorded_deliveries: 8,
        overs: '1.2',
        run_rate: 2.25,
        is_completed: true,
      },
      {
        innings_number: 2,
        batting_team: 'South',
        runs: 0,
        batter_runs: 0,
        extras: 0,
        wickets: 0,
        legal_balls: 0,
        recorded_deliveries: 0,
        overs: '0.0',
        run_rate: 0,
        is_completed: false,
      },
    ],
  });
  const html = renderToStaticMarkup(
    createElement(
      QueryClientProvider,
      { client },
      createElement(
        MemoryRouter,
        { initialEntries: ['/matches/match-1'] },
        createElement(
          Routes,
          null,
          createElement(Route, { path: '/matches/:id', element: createElement(MatchDetailPage) }),
        ),
      ),
    ),
  );

  assert.match(html, /3\/1/);
  assert.match(html, /1\.2/);
  assert.match(html, /0\/0/);
  assert.match(html, /0\.0/);
  assert.match(html, /Current/);
  assert.match(html, /No deliveries recorded yet/);
});
