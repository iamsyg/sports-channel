import { env } from './env';
import type { BallEvent } from '../types/ball';
import type { LiveBallMessage } from '../types/live';

export type LiveConnectionStatus = 'connecting' | 'connected' | 'disconnected';

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null;
}

function isBallEvent(value: unknown): value is BallEvent {
  return (
    isRecord(value) &&
    typeof value.id === 'string' &&
    typeof value.match_id === 'string' &&
    typeof value.innings_id === 'string' &&
    typeof value.batting_team === 'string' &&
    typeof value.seq === 'number' &&
    Number.isInteger(value.seq) &&
    typeof value.cycle_number === 'number' &&
    Number.isInteger(value.cycle_number) &&
    typeof value.innings_number === 'number' &&
    Number.isInteger(value.innings_number) &&
    typeof value.over_number === 'number' &&
    Number.isInteger(value.over_number) &&
    typeof value.ball_in_over === 'number' &&
    Number.isInteger(value.ball_in_over) &&
    typeof value.runs_off_bat === 'number' &&
    typeof value.extra_runs === 'number' &&
    (value.extra_type === null ||
      value.extra_type === 'wide' ||
      value.extra_type === 'no_ball' ||
      value.extra_type === 'bye' ||
      value.extra_type === 'leg_bye') &&
    typeof value.is_legal === 'boolean' &&
    typeof value.is_wicket === 'boolean' &&
    (value.wicket_type === null || typeof value.wicket_type === 'string') &&
    typeof value.batter_name === 'string' &&
    typeof value.bowler_name === 'string' &&
    (value.commentary === null || typeof value.commentary === 'string') &&
    typeof value.created_at === 'string'
  );
}

export function parseLiveBallMessage(raw: string, matchId: string): LiveBallMessage | null {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (
      !isRecord(parsed) ||
      parsed.type !== 'ball' ||
      typeof parsed.seq !== 'number' ||
      !Number.isInteger(parsed.seq) ||
      !isBallEvent(parsed.ball) ||
      parsed.ball.seq !== parsed.seq ||
      parsed.ball.match_id !== matchId
    ) {
      return null;
    }
    return parsed as unknown as LiveBallMessage;
  } catch {
    return null;
  }
}

export function createMatchLiveUrl(matchId: string, since: number): string {
  const url = new URL(env.apiBaseUrl);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = `${url.pathname.replace(/\/+$/, '')}/ws`;
  url.search = new URLSearchParams({ matchId, since: String(since) }).toString();
  return url.toString();
}
