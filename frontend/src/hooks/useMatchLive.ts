import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import {
  applyLiveBallEvent,
  applyLiveChatMessage,
  applyLiveCommentaryMessage,
  createMatchLiveUrl,
  getLiveReconnectDelayMs,
  isLivePongMessage,
  MAX_LIVE_RECONNECT_ATTEMPTS,
  parseLiveBallMessage,
  parseLiveChatMessage,
  parseLiveCommentaryMessage,
} from '../lib/matchLive';
import type { LiveConnectionStatus } from '../lib/matchLive';

const SEQUENCE_GAP_CLOSE_CODE = 4001;
const APPLY_FAILURE_CLOSE_CODE = 4002;
const HEARTBEAT_TIMEOUT_CLOSE_CODE = 4003;
const INVALID_EVENT_CLOSE_CODE = 1008;
const HEARTBEAT_INTERVAL_MS = 15_000;
const HEARTBEAT_TIMEOUT_MS = 5_000;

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
    let heartbeatTimer: ReturnType<typeof setInterval> | null = null;
    let pongTimer: ReturnType<typeof setTimeout> | null = null;
    let reconnectAttempts = 0;
    let disposed = false;

    function stopHeartbeat() {
      if (heartbeatTimer !== null) clearInterval(heartbeatTimer);
      if (pongTimer !== null) clearTimeout(pongTimer);
      heartbeatTimer = null;
      pongTimer = null;
    }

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
        if (activeSocket !== socket || disposed) return;
        setStatus('connected');
        void queryClient.invalidateQueries({ queryKey: ['match', matchId, 'chat'] });
        heartbeatTimer = setInterval(() => {
          if (activeSocket !== socket || socket.readyState !== WebSocket.OPEN || disposed) return;
          try {
            socket.send('{"type":"ping"}');
          } catch {
            socket.close();
            return;
          }
          if (pongTimer !== null) clearTimeout(pongTimer);
          pongTimer = setTimeout(() => {
            pongTimer = null;
            if (activeSocket === socket && !disposed) {
              socket.close(HEARTBEAT_TIMEOUT_CLOSE_CODE, 'Heartbeat timed out');
            }
          }, HEARTBEAT_TIMEOUT_MS);
        }, HEARTBEAT_INTERVAL_MS);
      });
      socket.addEventListener('message', (event: MessageEvent<unknown>) => {
        if (activeSocket !== socket || disposed || typeof event.data !== 'string') return;
        if (isLivePongMessage(event.data)) {
          if (pongTimer !== null) clearTimeout(pongTimer);
          pongTimer = null;
          return;
        }

        const chatMessage = parseLiveChatMessage(event.data, matchId);
        if (chatMessage) {
          applyLiveChatMessage(queryClient, matchId, chatMessage);
          return;
        }

        const commentaryMessage = parseLiveCommentaryMessage(event.data, matchId);
        if (commentaryMessage) {
          applyLiveCommentaryMessage(queryClient, matchId, commentaryMessage);
          return;
        }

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
          applyLiveBallEvent(queryClient, matchId, message);
          cursorRef.current = { matchId, seq: message.seq };
          setLastProcessedSeq(message.seq);
        } catch {
          socket.close(APPLY_FAILURE_CLOSE_CODE, 'Unable to apply ball event');
        }
      });
      socket.addEventListener('close', (event: CloseEvent) => {
        if (activeSocket === socket) activeSocket = null;
        stopHeartbeat();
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
      stopHeartbeat();
      activeSocket?.close();
    };
  }, [enabled, matchId, queryClient]);

  return { status, lastProcessedSeq };
}
