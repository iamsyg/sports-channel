import assert from 'node:assert/strict';
import { test } from 'node:test';
import { createRequire } from 'node:module';
import { build } from 'esbuild';

const require = createRequire(import.meta.url);
const compiled = await build({
  entryPoints: ['src/lib/matchLive.ts'],
  bundle: true,
  platform: 'node',
  format: 'cjs',
  define: { 'import.meta.env': '{}' },
  write: false,
});
const loaded = { exports: {} };
new Function('require', 'module', 'exports', compiled.outputFiles[0].text)(
  require,
  loaded,
  loaded.exports,
);
const {
  applyLiveBallEvent,
  applyLiveChatMessage,
  applyLiveCommentaryMessage,
  createMatchLiveUrl,
  getLiveReconnectDelayMs,
  isLivePongMessage,
  MAX_LIVE_RECONNECT_ATTEMPTS,
  mergeBallHistory,
  parseLiveBallMessage,
  parseLiveCommentaryMessage,
  parseLiveChatMessage,
} = loaded.exports;

const ball = {
  id: 'ball-1',
  match_id: 'match-1',
  innings_id: 'innings-1',
  cycle_number: 1,
  innings_number: 1,
  batting_team: 'North',
  seq: 3,
  over_number: 0,
  ball_in_over: 3,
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
};

test('builds the replay-ready WebSocket URL', () => {
  const url = new URL(createMatchLiveUrl('match 1', 2));
  assert.equal(url.protocol, 'ws:');
  assert.equal(url.pathname, '/ws');
  assert.equal(url.searchParams.get('matchId'), 'match 1');
  assert.equal(url.searchParams.get('since'), '2');
});

test('parses a valid ball event and rejects malformed or mismatched events', () => {
  const event = { type: 'ball', seq: ball.seq, ball };
  assert.deepEqual(parseLiveBallMessage(JSON.stringify(event), 'match-1'), event);
  assert.equal(parseLiveBallMessage('{bad json', 'match-1'), null);
  assert.equal(parseLiveBallMessage(JSON.stringify(event), 'other-match'), null);
  assert.equal(parseLiveBallMessage(JSON.stringify({ ...event, seq: 4 }), 'match-1'), null);
  assert.equal(
    parseLiveBallMessage(JSON.stringify({ type: 'chat', seq: 3, ball }), 'match-1'),
    null,
  );
});

test('reconnect delay has jitter and a fixed upper bound', () => {
  assert.equal(MAX_LIVE_RECONNECT_ATTEMPTS, 8);
  assert.equal(
    getLiveReconnectDelayMs(0, () => 0),
    500,
  );
  assert.equal(
    getLiveReconnectDelayMs(0, () => 1),
    1000,
  );
  assert.equal(
    getLiveReconnectDelayMs(10, () => 1),
    30_000,
  );
});

test('recognizes live heartbeat responses', () => {
  assert.equal(isLivePongMessage('{"type":"pong"}'), true);
  assert.equal(isLivePongMessage('{"type":"ball"}'), false);
  assert.equal(isLivePongMessage('{bad json'), false);
});

test('parses, match-scopes, and de-duplicates live chat events', () => {
  const message = {
    id: 'chat-1',
    match_id: 'match-1',
    user_id: 'user-1',
    sender_name: 'Fan',
    text: 'Great over',
    created_at: '2026-12-23T12:00:00Z',
  };
  const event = { type: 'chat', message };
  assert.deepEqual(parseLiveChatMessage(JSON.stringify(event), 'match-1'), message);
  assert.equal(parseLiveChatMessage(JSON.stringify(event), 'other-match'), null);
  assert.equal(parseLiveChatMessage(JSON.stringify({ type: 'ball', message }), 'match-1'), null);

  let history = [message];
  const queryClient = {
    setQueryData(_key, update) {
      history = update(history);
    },
  };
  applyLiveChatMessage(queryClient, 'match-1', message);
  applyLiveChatMessage(queryClient, 'match-1', { ...message, id: 'chat-2', text: 'Another one' });
  assert.deepEqual(history.map((item) => item.id), ['chat-1', 'chat-2']);
});

test('applies a separate commentary event to its matching ball sequence', () => {
  const commentaryEvent = {
    type: 'commentary',
    match_id: 'match-1',
    seq: 3,
    status: 'complete',
    text: 'A crisp drive races away.',
  };
  assert.deepEqual(
    parseLiveCommentaryMessage(JSON.stringify(commentaryEvent), 'match-1'),
    commentaryEvent,
  );
  assert.equal(parseLiveCommentaryMessage(JSON.stringify(commentaryEvent), 'other-match'), null);

  let history = { balls: [{ ...ball, seq: 3, ai_commentary_status: 'pending' }] };
  const queryClient = {
    setQueryData(_key, update) {
      history = update(history);
    },
  };
  applyLiveCommentaryMessage(queryClient, 'match-1', commentaryEvent);
  assert.equal(history.balls[0].seq, 3);
  assert.equal(history.balls[0].ai_commentary, commentaryEvent.text);
  assert.equal(history.balls[0].ai_commentary_status, 'complete');
});

test('applies a live ball once and refreshes the authoritative scoreboard', () => {
  let history = { balls: [{ ...ball, id: 'ball-2', seq: 2 }] };
  const invalidations = [];
  const queryClient = {
    setQueryData(_key, update) {
      history = update(history);
    },
    invalidateQueries(filters) {
      invalidations.push(filters);
      return Promise.resolve();
    },
  };
  const message = { type: 'ball', seq: 3, ball };

  applyLiveBallEvent(queryClient, 'match-1', message);
  applyLiveBallEvent(queryClient, 'match-1', message);
  history = mergeBallHistory(history, { balls: [{ ...ball, id: 'ball-2', seq: 2 }] });

  assert.deepEqual(
    history.balls.map((item) => item.seq),
    [2, 3],
  );
  assert.deepEqual(invalidations[0].queryKey, ['match', 'match-1', 'scoreboard']);
});
