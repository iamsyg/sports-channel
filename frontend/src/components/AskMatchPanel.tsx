import { useState } from 'react';
import { ApiError } from '../lib/apiClient';
import { askMatchData } from '../lib/askMatchApi';
import type { AskMatchDataResponse } from '../types/askMatch';

const EXAMPLE_QUESTIONS = [
  'Who is the top scorer?',
  'How many runs has North scored?',
  'How many wickets have fallen?',
  'What is the current run rate?',
  'How many runs were scored in the last over?',
];

export function AskMatchPanel({ matchId }: { matchId: string }) {
  const [question, setQuestion] = useState('');
  const [result, setResult] = useState<AskMatchDataResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || isLoading) return;

    setIsLoading(true);
    setError('');
    setResult(null);
    try {
      setResult(await askMatchData(matchId, trimmedQuestion));
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'Could not retrieve match data. Please try again.',
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <section
      className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5"
      aria-labelledby="ask-match-heading"
    >
      <h2 id="ask-match-heading" className="text-lg font-semibold text-slate-50">
        Ask the match
      </h2>
      <p className="mt-1 text-sm text-slate-400">
        Get facts calculated from this match’s recorded deliveries.
      </p>

      <div className="mt-3 flex flex-wrap gap-2" aria-label="Example questions">
        {EXAMPLE_QUESTIONS.map((example) => (
          <button
            key={example}
            type="button"
            disabled={isLoading}
            onClick={() => {
              setQuestion(example);
              setResult(null);
              setError('');
            }}
            className="rounded-full border border-slate-700 px-3 py-1.5 text-xs text-slate-300 hover:border-emerald-500 hover:text-emerald-200 disabled:opacity-50"
          >
            {example}
          </button>
        ))}
      </div>

      <form className="mt-4" onSubmit={(event) => void submit(event)}>
        <label htmlFor="ask-match-question" className="sr-only">
          Ask a question about this match
        </label>
        <textarea
          id="ask-match-question"
          value={question}
          onChange={(event) => {
            setQuestion(event.target.value);
            setResult(null);
            setError('');
          }}
          maxLength={300}
          rows={2}
          placeholder="Ask about scorers, totals, wickets, run rate, or the last over…"
          disabled={isLoading}
          className="w-full resize-y rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100 placeholder:text-slate-500 focus:border-emerald-500 focus:outline-none disabled:opacity-60"
        />
        <div className="mt-2 flex items-center justify-between gap-3">
          <span className="text-xs text-slate-500">{question.length}/300</span>
          <button
            type="submit"
            disabled={!question.trim() || isLoading}
            className="rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {isLoading ? 'Checking match data…' : 'Ask'}
          </button>
        </div>
      </form>

      {isLoading ? (
        <p className="mt-3 text-sm text-slate-400" role="status">
          Looking up recorded match data…
        </p>
      ) : null}
      {error ? (
        <p className="mt-3 text-sm text-rose-300" role="alert">
          {error}
        </p>
      ) : null}
      {result && !result.supported ? (
        <p className="mt-3 rounded-lg border border-amber-900/70 bg-amber-950/30 p-3 text-sm text-amber-200" role="status">
          {result.reason ?? 'That question is not supported yet.'}
        </p>
      ) : null}
      {result?.supported ? (
        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 p-3" aria-live="polite">
          <h3 className="text-sm font-semibold text-emerald-200">Match data</h3>
          {result.facts.length > 0 ? (
            <dl className="mt-2 grid gap-2 sm:grid-cols-2">
              {result.facts.map((fact) => (
                <div key={fact.key} className="rounded-md bg-slate-900 px-3 py-2">
                  <dt className="text-xs text-slate-400">{fact.label}</dt>
                  <dd className="mt-1 text-sm font-medium text-slate-100">
                    {fact.value ?? 'Not available'}
                  </dd>
                </div>
              ))}
            </dl>
          ) : (
            <p className="mt-2 text-sm text-slate-400">
              This statistic is supported, but there is not enough recorded data yet.
            </p>
          )}
        </div>
      ) : null}
    </section>
  );
}
