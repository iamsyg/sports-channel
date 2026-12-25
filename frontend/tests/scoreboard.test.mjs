import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { build } from 'esbuild';

const require = createRequire(import.meta.url);
const compiled = await build({
  entryPoints: ['src/lib/scoreboardAdapter.ts'],
  bundle: true,
  platform: 'node',
  format: 'cjs',
  write: false,
});
const loaded = { exports: {} };
new Function('require', 'module', 'exports', compiled.outputFiles[0].text)(
  require,
  loaded,
  loaded.exports,
);
const { adaptBallHistoryToScoreboard } = loaded.exports;

test('adapts stored ball history into legal-ball score totals', () => {
  const response = adaptBallHistoryToScoreboard('match-1', 1, 20, [
    {
      id: 'ball-2',
      match_id: 'match-1',
      innings_id: 'innings-1',
      innings_number: 1,
      batting_team: 'North',
      seq: 2,
      over_number: 0,
      ball_in_over: 2,
      runs_off_bat: 0,
      extra_runs: 2,
      extra_type: 'wide',
      is_legal: false,
      is_wicket: false,
      wicket_type: null,
      batter_name: 'Batter A',
      bowler_name: 'Bowler B',
      commentary: null,
      created_at: '2026-12-23T00:00:00Z',
    },
    {
      id: 'ball-1',
      match_id: 'match-1',
      innings_id: 'innings-1',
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
      created_at: '2026-12-23T00:00:00Z',
    },
  ]);

  assert.deepEqual(response.innings[0], {
    innings_number: 1,
    batting_team: 'North',
    runs: 6,
    batter_runs: 4,
    extras: 2,
    wickets: 0,
    legal_balls: 1,
    recorded_deliveries: 2,
    overs: '0.1',
    run_rate: 36,
    is_completed: false,
  });
});
