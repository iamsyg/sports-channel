import { env } from './env';
import type { QueryClient } from '@tanstack/react-query';
import type { BallEvent, BallHistoryResponse } from '../types/ball';
import type { LiveBallMessage } from '../types/live';
import type { ChatMessage } from '../types/chat';

export type LiveConnectionStatus =
  'connecting' | 'connected' | 'reconnecting' | 'disconnected' | 'retry_exhausted';

export const MAX_LIVE_RECONNECT_ATTEMPTS = 8;
const INITIAL_RECONNECT_DELAY_MS = 1_000;
const MAX_RECONNECT_DELAY_MS = 30_000;

export function getLiveReconnectDelayMs(attempt: number, random = Math.random): number {
  const exponent = Math.min(Math.max(0, Math.floor(attempt)), 5);
  const ceiling = Math.min(MAX_RECONNECT_DELAY_MS, INITIAL_RECONNECT_DELAY_MS * 2 ** exponent);
  return Math.floor(ceiling / 2 + random() * (ceiling / 2));
}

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
    (value.ai_commentary === undefined || value.ai_commentary === null || typeof value.ai_commentary === 'string') &&
    (value.ai_commentary_status === undefined ||
      value.ai_commentary_status === null ||
      value.ai_commentary_status === 'pending' ||
      value.ai_commentary_status === 'generating' ||
      value.ai_commentary_status === 'complete' ||
      value.ai_commentary_status === 'failed') &&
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

export function isLivePongMessage(raw: string): boolean {
  try {
    const parsed: unknown = JSON.parse(raw);
    return isRecord(parsed) && parsed.type === 'pong';
  } catch {
    return false;
  }
}

export function parseLiveChatMessage(raw: string, matchId: string): ChatMessage | null {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (!isRecord(parsed) || parsed.type !== 'chat' || !isRecord(parsed.message)) return null;
    const message = parsed.message;
    if (
      typeof message.id !== 'string' ||
      message.match_id !== matchId ||
      typeof message.user_id !== 'string' ||
      typeof message.sender_name !== 'string' ||
      typeof message.text !== 'string' ||
      typeof message.created_at !== 'string' ||
      Number.isNaN(Date.parse(message.created_at))
    ) return null;
    return message as unknown as ChatMessage;
  } catch {
    return null;
  }
}

export interface LiveCommentaryMessage {
  type: 'commentary';
  match_id: string;
  seq: number;
  status: 'pending' | 'generating' | 'complete' | 'failed';
  text: string | null;
  error_message?: string | null;
  error_status_code?: number | null;
}

export function parseLiveCommentaryMessage(
  raw: string,
  matchId: string,
): LiveCommentaryMessage | null {
  try {
    const parsed: unknown = JSON.parse(raw);
    if (
      !isRecord(parsed) ||
      parsed.type !== 'commentary' ||
      parsed.match_id !== matchId ||
      typeof parsed.seq !== 'number' ||
      !Number.isInteger(parsed.seq) ||
      (parsed.status !== 'pending' &&
        parsed.status !== 'generating' &&
        parsed.status !== 'complete' &&
        parsed.status !== 'failed') ||
      (parsed.text !== null && typeof parsed.text !== 'string') ||
      (parsed.status === 'complete' && typeof parsed.text !== 'string') ||
      (parsed.error_message !== undefined &&
        parsed.error_message !== null &&
        typeof parsed.error_message !== 'string') ||
      (parsed.error_status_code !== undefined &&
        parsed.error_status_code !== null &&
        typeof parsed.error_status_code !== 'number')
    ) {
      return null;
    }
    return parsed as unknown as LiveCommentaryMessage;
  } catch {
    return null;
  }
}

export function applyLiveCommentaryMessage(
  queryClient: QueryClient,
  matchId: string,
  message: LiveCommentaryMessage,
): void {
  queryClient.setQueryData<BallHistoryResponse>(['match', matchId, 'balls', 0], (current) => {
    if (!current) return current;
    return {
      balls: current.balls.map((ball) =>
        ball.seq === message.seq
          ? {
              ...ball,
              ai_commentary: message.text,
              ai_commentary_status: message.status,
              ai_commentary_error: message.error_message ?? null,
              ai_commentary_error_status_code: message.error_status_code ?? null,
            }
          : ball,
      ),
    };
  });
}

export function applyLiveChatMessage(
  queryClient: QueryClient,
  matchId: string,
  message: ChatMessage,
): void {
  queryClient.setQueryData<ChatMessage[]>(['match', matchId, 'chat'], (current = []) =>
    [...current.filter((item) => item.id !== message.id), message]
      .sort((left, right) => left.created_at.localeCompare(right.created_at))
      .slice(-50),
  );
}

export function applyLiveBallEvent(
  queryClient: QueryClient,
  matchId: string,
  message: LiveBallMessage,
): void {
  queryClient.setQueryData<BallHistoryResponse>(['match', matchId, 'balls', 0], (current) => {
    return mergeBallHistory(current, { balls: [message.ball] });
  });
  void queryClient.invalidateQueries({ queryKey: ['match', matchId, 'scoreboard'] });
}

export function mergeBallHistory(
  current: BallHistoryResponse | undefined,
  incoming: BallHistoryResponse,
): BallHistoryResponse {
  const existing = current?.balls ?? [];
  const knownSequences = new Set(existing.map((ball) => ball.seq));
  const newBalls = incoming.balls.filter((ball) => !knownSequences.has(ball.seq));
  if (current && newBalls.length === 0) return current;
  return { balls: [...existing, ...newBalls].sort((a, b) => a.seq - b.seq) };
}

export function createMatchLiveUrl(matchId: string, since: number): string {
  const url = new URL(env.apiBaseUrl);
  url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';
  url.pathname = `${url.pathname.replace(/\/+$/, '')}/ws`;
  url.search = new URLSearchParams({ matchId, since: String(since) }).toString();
  return url.toString();
}
