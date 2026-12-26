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
    is_demo: true,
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
    current_cycle_number: 1,
    current_innings_number: 2,
    innings: [
      {
        cycle_number: 1,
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
        cycle_number: 1,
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
  assert.match(html, /DEMO · LIVE/);
  assert.match(html, /sm:grid-cols-2/);
  assert.match(html, /Waiting for the first simulated delivery/);
  assert.match(html, /No deliveries recorded yet/);
});

const ballFeedBuild = await build({
  entryPoints: ['src/components/BallFeed.tsx'],
  bundle: true,
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  write: false,
});
const ballFeedModule = { exports: {} };
new Function('require', 'module', 'exports', ballFeedBuild.outputFiles[0].text)(
  require,
  ballFeedModule,
  ballFeedModule.exports,
);
const { BallFeed } = ballFeedModule.exports;

test('shows demo live state and last saved delivery time', () => {
  const html = renderToStaticMarkup(
    createElement(BallFeed, {
      balls: [
        {
          id: 'ball-1',
          match_id: 'match-1',
          innings_id: 'innings-1',
          cycle_number: 1,
          innings_number: 1,
          batting_team: 'North',
          seq: 1,
          over_number: 0,
          ball_in_over: 1,
          runs_off_bat: 4,
          extra_runs: 0,
          extra_type: null,
          is_legal: true,
          is_wicket: false,
          wicket_type: null,
          batter_name: 'Batter A',
          bowler_name: 'Bowler B',
          commentary: 'Four runs',
          created_at: '2026-12-23T12:00:00Z',
        },
      ],
      isPending: false,
      isError: false,
      onRetry: () => {},
      isDemo: true,
      status: 'live',
      lastUpdated: '2026-12-23T12:00:00Z',
    }),
  );
  assert.match(html, /DEMO/);
  assert.match(html, /LIVE/);
  assert.match(html, /Last updated at/);
  assert.match(html, /Four runs/);
});

const commentaryBuild = await build({
  entryPoints: ['src/components/AICommentaryPanel.tsx'],
  bundle: true,
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  write: false,
});
const commentaryModule = { exports: {} };
new Function('require', 'module', 'exports', commentaryBuild.outputFiles[0].text)(
  require,
  commentaryModule,
  commentaryModule.exports,
);
const { AICommentaryPanel } = commentaryModule.exports;

test('shows a dedicated unavailable state for failed AI commentary', () => {
  const html = renderToStaticMarkup(
    createElement(AICommentaryPanel, {
      balls: [
        {
          id: 'ball-1',
          match_id: 'match-1',
          innings_id: 'innings-1',
          cycle_number: 1,
          innings_number: 1,
          batting_team: 'North',
          seq: 1,
          over_number: 0,
          ball_in_over: 1,
          runs_off_bat: 4,
          extra_runs: 0,
          extra_type: null,
          is_legal: true,
          is_wicket: false,
          wicket_type: null,
          batter_name: 'Batter A',
          bowler_name: 'Bowler B',
          commentary: null,
          ai_commentary: null,
          ai_commentary_status: 'failed',
          created_at: '2026-12-23T12:00:00Z',
        },
      ],
      isPaused: true,
    }),
  );
  assert.match(html, /AI commentary/);
  assert.match(html, /provider request failed/);
  assert.match(html, /admin can resume it/);
});

const askMatchBuild = await build({
  entryPoints: ['src/components/AskMatchPanel.tsx'],
  bundle: true,
  packages: 'external',
  platform: 'node',
  format: 'cjs',
  jsx: 'automatic',
  define: { 'import.meta.env': '{}' },
  write: false,
});
const askMatchModule = { exports: {} };
new Function('require', 'module', 'exports', askMatchBuild.outputFiles[0].text)(
  require,
  askMatchModule,
  askMatchModule.exports,
);
const { AskMatchPanel } = askMatchModule.exports;

test('renders Ask the Match input and deterministic example questions', () => {
  const html = renderToStaticMarkup(createElement(AskMatchPanel, { matchId: 'match-1' }));
  assert.match(html, /Ask the match/);
  assert.match(html, /Who is the top scorer\?/);
  assert.match(html, /How many runs were scored in the last over\?/);
  assert.match(html, /Get facts calculated from this match’s recorded deliveries/);
});
