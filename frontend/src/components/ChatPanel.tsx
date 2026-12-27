import { useEffect, useRef, useState } from 'react';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ApiError } from '../lib/apiClient';
import { useOptionalAuth } from '../lib/authContext';
import { fetchChatHistory, sendChatMessage } from '../lib/chatApi';
import type { ChatMessage } from '../types/chat';

const MAX_MESSAGE_LENGTH = 1000;

export function ChatPanel({ matchId }: { matchId: string }) {
  const user = useOptionalAuth()?.user ?? null;
  const queryClient = useQueryClient();
  const queryKey = ['match', matchId, 'chat'] as const;
  const [text, setText] = useState('');
  const [sendState, setSendState] = useState<'idle' | 'sending' | 'sent' | 'failed'>('idle');
  const [sendError, setSendError] = useState('');
  const [moderationRejected, setModerationRejected] = useState(false);
  const [cooldownUntil, setCooldownUntil] = useState(0);
  const successfulSendTimes = useRef<number[]>([]);
  const isRateLimited = Date.now() < cooldownUntil;
  const history = useQuery({
    queryKey,
    queryFn: () => fetchChatHistory(matchId),
    refetchInterval: 5_000,
  });

  useEffect(() => {
    if (cooldownUntil <= Date.now()) return;
    const timer = setTimeout(() => {
      setCooldownUntil(0);
      setSendState('idle');
      setSendError('');
    }, cooldownUntil - Date.now());
    return () => clearTimeout(timer);
  }, [cooldownUntil]);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = text.trim();
    if (!trimmed || !user || sendState === 'sending' || isRateLimited) return;

    setSendState('sending');
    setSendError('');
    setModerationRejected(false);
    try {
      const created = await sendChatMessage(matchId, { text: trimmed });
      queryClient.setQueryData<ChatMessage[]>(queryKey, (previous = []) =>
        [...previous.filter((message) => message.id !== created.id), created]
          .sort((left, right) => left.created_at.localeCompare(right.created_at))
          .slice(-50),
      );
      const sentAt = Date.now();
      const recentSends = successfulSendTimes.current.filter((timestamp) => sentAt - timestamp < 10_000);
      recentSends.push(sentAt);
      successfulSendTimes.current = recentSends;
      if (recentSends.length >= 5) setCooldownUntil(recentSends[0] + 10_000);
      setText('');
      setSendState('sent');
    } catch (cause) {
      setSendState('failed');
      setModerationRejected(cause instanceof ApiError && cause.status === 422);
      if (cause instanceof ApiError && cause.status === 429) {
        setCooldownUntil(Date.now() + (cause.retryAfterSeconds ?? 10) * 1000);
      }
      setSendError(
        cause instanceof ApiError
          ? cause.status === 422 || cause.message.includes(`HTTP ${cause.status}`)
            ? cause.message
            : `${cause.message} (HTTP ${cause.status})`
          : 'Message could not be sent. Please try again.',
      );
    }
  }

  return (
    <section
      id="match-chat"
      className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60"
      aria-labelledby="chat-title"
    >
      <h2 id="chat-title" className="border-b border-slate-800 px-4 py-3 text-lg font-semibold text-slate-50">
        Fan chat
      </h2>
      {history.isPending ? <p className="p-4 text-sm text-slate-400" role="status">Loading recent messages…</p> : null}
      {history.isError ? (
        <div className="p-4 text-sm" role="alert">
          <p className="text-rose-300">Unable to load chat history.</p>
          <button className="mt-2 text-emerald-300 underline" onClick={() => void history.refetch()}>
            Try again
          </button>
        </div>
      ) : null}
      {history.isSuccess && history.data.length === 0 ? (
        <p className="p-4 text-sm text-slate-400">No messages yet. Start the conversation.</p>
      ) : null}
      {history.isSuccess && history.data.length > 0 ? (
        <ol className="max-h-96 space-y-3 overflow-y-auto px-4 py-4" aria-live="polite" aria-relevant="additions">
          {history.data.map((message) => (
            <li key={message.id} className="rounded-lg bg-slate-950/60 px-3 py-2">
              <div className="flex items-baseline justify-between gap-3">
                <span className={`truncate text-sm font-medium ${message.user_id === user?.id ? 'text-emerald-300' : 'text-slate-200'}`}>
                  {message.sender_name}{message.user_id === user?.id ? ' · you' : ''}
                </span>
                <time className="shrink-0 text-xs text-slate-500" dateTime={message.created_at}>
                  {new Date(message.created_at).toLocaleTimeString([], { hour: 'numeric', minute: '2-digit' })}
                </time>
              </div>
              <p className="mt-1 whitespace-pre-wrap break-words text-sm text-slate-300">{message.text}</p>
            </li>
          ))}
        </ol>
      ) : null}
      <div className="border-t border-slate-800 p-4">
        {user ? (
          <form onSubmit={(event) => void submit(event)}>
            <label htmlFor="chat-message" className="sr-only">Write a chat message</label>
            <textarea
              id="chat-message"
              value={text}
              maxLength={MAX_MESSAGE_LENGTH}
              rows={2}
              disabled={sendState === 'sending' || isRateLimited}
              onChange={(event) => {
                setText(event.target.value);
                setModerationRejected(false);
                if (sendState === 'sent' || sendState === 'failed') setSendState('idle');
              }}
              placeholder="Join the match discussion…"
              className="w-full resize-y rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none"
            />
            <div className="mt-2 flex items-center justify-between gap-3">
              <span className="text-xs text-slate-500">{text.length}/{MAX_MESSAGE_LENGTH}</span>
              <button
                type="submit"
                disabled={!text.trim() || sendState === 'sending' || isRateLimited}
                className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50"
              >
                {sendState === 'sending' ? 'Sending…' : 'Send message'}
              </button>
            </div>
            {sendState === 'sent' ? <p className="mt-2 text-sm text-emerald-300" role="status">Message sent.</p> : null}
            {sendState === 'failed' && moderationRejected ? (
              <p className="mt-2 text-sm text-amber-300" role="status">
                {sendError} Your draft is still here so you can edit it.
              </p>
            ) : null}
            {sendState === 'failed' && !moderationRejected ? (
              <p className="mt-2 text-sm text-rose-300" role="alert">{sendError}</p>
            ) : null}
            {isRateLimited ? (
              <p className="mt-2 text-sm text-amber-300" role="status">
                You’ve reached the chat limit. Please wait for the window to reset.
              </p>
            ) : null}
          </form>
        ) : (
          <p className="text-sm text-slate-300">
            <Link className="text-emerald-300 underline" to="/login">Log in</Link> to join the chat.
          </p>
        )}
      </div>
    </section>
  );
}
