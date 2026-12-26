import { useState } from 'react';
import { Link } from 'react-router-dom';
import { useOptionalAuth } from '../lib/authContext';
import { ApiError } from '../lib/apiClient';
import { submitPrediction } from '../lib/predictionApi';
import type { PredictionBucket } from '../types/prediction';
import type { MatchSummary } from '../types/match';
import type { ScoreboardResponse } from '../types/scoreboard';

const BUCKETS: PredictionBucket[] = ['0-5', '6-10', '11+'];

export function PredictionPanel({
  match,
  scoreboard,
}: {
  match: MatchSummary;
  scoreboard: ScoreboardResponse;
}) {
  const user = useOptionalAuth()?.user ?? null;
  const [selected, setSelected] = useState<PredictionBucket | null>(null);
  const [state, setState] = useState<'idle' | 'submitting' | 'submitted' | 'failed'>('idle');
  const [error, setError] = useState('');
  const innings = scoreboard.current_innings_number ?? 1;
  const currentInnings = scoreboard.innings.find(
    (entry) =>
      entry.cycle_number === scoreboard.current_cycle_number && entry.innings_number === innings,
  );
  const over = Math.floor((currentInnings?.legal_balls ?? 0) / 6) + 1;

  async function submit() {
    if (!selected || state === 'submitting' || state === 'submitted') return;
    setState('submitting');
    setError('');
    try {
      await submitPrediction(match.id, { innings, over, bucket: selected });
      setState('submitted');
    } catch (cause) {
      setState('failed');
      setError(
        cause instanceof ApiError && cause.status === 409
          ? 'You already submitted a prediction for this over.'
          : 'Prediction could not be submitted. Please try again.',
      );
    }
  }

  return (
    <section className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5" aria-labelledby="prediction-title">
      <h2 id="prediction-title" className="text-lg font-semibold text-slate-50">
        Predict runs this over
      </h2>
      <p className="mt-1 text-sm text-slate-400">
        Innings {innings} · Over {over}
      </p>
      {!user ? (
        <p className="mt-4 text-sm text-slate-300">
          <Link className="text-emerald-300 underline" to="/login">Log in</Link> to submit a prediction.
        </p>
      ) : user.role !== 'fan' ? (
        <p className="mt-4 text-sm text-slate-400">Predictions are available to fan accounts.</p>
      ) : state === 'submitted' ? (
        <p className="mt-4 text-sm text-emerald-300" role="status">Prediction submitted.</p>
      ) : (
        <>
          <div className="mt-4 grid grid-cols-3 gap-2" role="group" aria-label="Predicted runs">
            {BUCKETS.map((bucket) => (
              <button
                key={bucket}
                type="button"
                aria-pressed={selected === bucket}
                disabled={state === 'submitting'}
                onClick={() => setSelected(bucket)}
                className={`rounded-lg border px-3 py-2 text-sm font-medium ${selected === bucket ? 'border-emerald-400 bg-emerald-400/15 text-emerald-200' : 'border-slate-700 text-slate-200'}`}
              >
                {bucket}
              </button>
            ))}
          </div>
          <button
            type="button"
            disabled={!selected || state === 'submitting'}
            onClick={() => void submit()}
            className="mt-3 rounded-lg bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 disabled:cursor-not-allowed disabled:opacity-50"
          >
            {state === 'submitting' ? 'Submitting…' : 'Submit prediction'}
          </button>
          {state === 'failed' ? <p className="mt-2 text-sm text-rose-300" role="alert">{error}</p> : null}
        </>
      )}
    </section>
  );
}
