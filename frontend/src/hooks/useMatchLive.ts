import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  createMatchLiveUrl,
  getLiveReconnectDelayMs,
  MAX_LIVE_RECONNECT_ATTEMPTS,
  parseLiveBallMessage,
} from '../lib/matchLive';
import type { LiveConnectionStatus } from '../lib/matchLive';
import type { BallHistoryResponse } from '../types/ball';

const SEQUENCE_GAP_CLOSE_CODE = 4001;
const APPLY_FAILURE_CLOSE_CODE = 4002;
const INVALID_EVENT_CLOSE_CODE = 1008;

export function useMatchLive(matchId: string, enabled: boolean, initialSeq: number) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<LiveConnectionStatus>('disconnected');
  const [lastProcessedSeq, setLastProcessedSeq] = useState(initialSeq);
  const cursorRef = useRef({ matchId, seq: initialSeq });
  const wasEnabledRef = useRef(false);

  if (cursorRef.current.matchId !== matchId || !enabled || !wasEnabledRef.current) {
    cursorRef.current = { matchId, seq: initialSeq };
  }
  wasEnabledRef.current = enabled;

  useEffect(() => {
    if (!enabled || !matchId) {
      setStatus('disconnected');
      return;
    }

    let activeSocket: WebSocket | null = null;
    let reconnectTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectAttempts = 0;
    let disposed = false;

    function scheduleReconnect() {
      if (disposed || reconnectTimer !== null) return;
      if (reconnectAttempts >= MAX_LIVE_RECONNECT_ATTEMPTS) {
        setStatus('retry_exhausted');
        return;
      }

      const delay = getLiveReconnectDelayMs(reconnectAttempts);
      reconnectAttempts += 1;
      setStatus('reconnecting');
      reconnectTimer = setTimeout(() => {
        reconnectTimer = null;
        connect();
      }, delay);
    }

    function connect() {
      if (disposed) return;
      setStatus(reconnectAttempts === 0 ? 'connecting' : 'reconnecting');

      let socket: WebSocket;
      try {
        socket = new WebSocket(createMatchLiveUrl(matchId, cursorRef.current.seq));
      } catch {
        scheduleReconnect();
        return;
      }
      activeSocket = socket;

      socket.addEventListener('open', () => {
        if (activeSocket === socket && !disposed) setStatus('connected');
      });
      socket.addEventListener('message', (event: MessageEvent<unknown>) => {
        if (activeSocket !== socket || disposed || typeof event.data !== 'string') return;

        const message = parseLiveBallMessage(event.data, matchId);
        if (!message) {
          socket.close(INVALID_EVENT_CLOSE_CODE, 'Invalid ball event');
          return;
        }

        const lastSeq = cursorRef.current.seq;
        if (message.seq <= lastSeq) return;
        if (message.seq !== lastSeq + 1) {
          socket.close(SEQUENCE_GAP_CLOSE_CODE, 'Ball sequence gap');
          return;
        }

        try {
          queryClient.setQueryData<BallHistoryResponse>(
            ['match', matchId, 'balls', 0],
            (current) => {
              const balls = current?.balls ?? [];
              if (balls.some((ball) => ball.seq === message.seq)) return current;
              return { balls: [...balls, message.ball].sort((a, b) => a.seq - b.seq) };
            },
          );
          cursorRef.current = { matchId, seq: message.seq };
          setLastProcessedSeq(message.seq);
          void queryClient.invalidateQueries({ queryKey: ['match', matchId, 'scoreboard'] });
        } catch {
          socket.close(APPLY_FAILURE_CLOSE_CODE, 'Unable to apply ball event');
        }
      });
      socket.addEventListener('close', (event: CloseEvent) => {
        if (activeSocket === socket) activeSocket = null;
        if (disposed) return;
        if (event.code === INVALID_EVENT_CLOSE_CODE) {
          setStatus('disconnected');
          return;
        }
        scheduleReconnect();
      });
      socket.addEventListener('error', () => {
        if (activeSocket === socket) socket.close();
      });
    }

    setLastProcessedSeq(cursorRef.current.seq);
    connect();

    return () => {
      disposed = true;
      if (reconnectTimer !== null) clearTimeout(reconnectTimer);
      activeSocket?.close();
    };
  }, [enabled, matchId, queryClient]);

  return { status, lastProcessedSeq };
}
