import { useEffect, useRef, useState } from 'react';
import { useQueryClient } from '@tanstack/react-query';
import { createMatchLiveUrl, parseLiveBallMessage } from '../lib/matchLive';
import type { LiveConnectionStatus } from '../lib/matchLive';
import type { BallHistoryResponse } from '../types/ball';

export function useMatchLive(matchId: string, enabled: boolean, initialSeq: number) {
  const queryClient = useQueryClient();
  const [status, setStatus] = useState<LiveConnectionStatus>('disconnected');
  const [lastProcessedSeq, setLastProcessedSeq] = useState(initialSeq);
  const sessionRef = useRef({ matchId, initialSeq });
  const wasEnabledRef = useRef(false);

  if (sessionRef.current.matchId !== matchId || !enabled || !wasEnabledRef.current) {
    sessionRef.current = { matchId, initialSeq };
  }
  wasEnabledRef.current = enabled;

  useEffect(() => {
    if (!enabled || !matchId) {
      setStatus('disconnected');
      return;
    }

    let processedSeq = sessionRef.current.initialSeq;
    setLastProcessedSeq(processedSeq);
    setStatus('connecting');
    const socket = new WebSocket(createMatchLiveUrl(matchId, processedSeq));

    socket.addEventListener('open', () => setStatus('connected'));
    socket.addEventListener('message', (event: MessageEvent<unknown>) => {
      if (typeof event.data !== 'string') return;
      const message = parseLiveBallMessage(event.data, matchId);
      if (!message || message.seq <= processedSeq) return;

      processedSeq = message.seq;
      setLastProcessedSeq(processedSeq);
      queryClient.setQueryData<BallHistoryResponse>(['match', matchId, 'balls', 0], (current) => {
        const balls = current?.balls ?? [];
        if (balls.some((ball) => ball.seq === message.seq)) return current;
        return { balls: [...balls, message.ball].sort((a, b) => a.seq - b.seq) };
      });
      void queryClient.invalidateQueries({ queryKey: ['match', matchId, 'scoreboard'] });
    });
    socket.addEventListener('close', () => setStatus('disconnected'));
    socket.addEventListener('error', () => setStatus('disconnected'));

    return () => {
      socket.close();
      setStatus('disconnected');
    };
  }, [enabled, matchId, queryClient]);

  return { status, lastProcessedSeq };
}
