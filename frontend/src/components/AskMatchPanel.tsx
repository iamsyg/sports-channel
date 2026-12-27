import { useState } from 'react';
import { ApiError } from '../lib/apiClient';
import { askMatchQuestion } from '../lib/askMatchApi';

const EXAMPLE_QUESTIONS = [
  'Who is the top scorer?',
  'How many runs has North scored?',
  'How many wickets have fallen?',
  'What is the current run rate?',
  'How many runs were scored in the last over?',
];

export function AskMatchPanel({ matchId }: { matchId: string }) {
  const [question, setQuestion] = useState('');
  const [answer, setAnswer] = useState('');
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState('');

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmedQuestion = question.trim();
    if (!trimmedQuestion || isLoading) return;

    setIsLoading(true);
    setError('');
    setAnswer('');
    try {
      const result = await askMatchQuestion(matchId, trimmedQuestion);
      setAnswer(result.answer);
    } catch (cause) {
      setError(
        cause instanceof ApiError
          ? cause.message.includes(`HTTP ${cause.status}`)
            ? cause.message
            : `${cause.message} (HTTP ${cause.status})`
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
              setAnswer('');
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
            setAnswer('');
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
          Checking recorded match data and preparing an answer…
        </p>
      ) : null}
      {error ? (
        <p className="mt-3 text-sm text-rose-300" role="alert">
          {error}
        </p>
      ) : null}
      {answer ? (
        <div className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 p-3" aria-live="polite">
          <h3 className="text-sm font-semibold text-emerald-200">Answer</h3>
          <p className="mt-2 text-sm text-slate-100">{answer}</p>
        </div>
      ) : null}
    </section>
  );
}
