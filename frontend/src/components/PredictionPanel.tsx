import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { useOptionalAuth } from '../lib/authContext';
import { ApiError } from '../lib/apiClient';
import { fetchPredictionWindow, submitPrediction } from '../lib/predictionApi';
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
  const cycleNumber = scoreboard.current_cycle_number;
  const currentInnings = scoreboard.innings.find(
    (entry) =>
      entry.cycle_number === scoreboard.current_cycle_number && entry.innings_number === innings,
  );
  const over = Math.floor((currentInnings?.legal_balls ?? 0) / 6) + 1;
  const localWindowClosedReason =
    match.status !== 'live'
      ? 'Predictions are closed because the match is not live.'
      : !currentInnings || currentInnings.is_completed
        ? 'Predictions are closed because the innings is complete.'
        : over > match.overs_per_innings
          ? 'The innings has no more overs to predict.'
          : null;
  const windowQuery = useQuery({
    queryKey: ['match', match.id, 'prediction-window', cycleNumber, innings, over],
    queryFn: () => fetchPredictionWindow(match.id, cycleNumber, innings, over),
    enabled: localWindowClosedReason === null,
    refetchInterval: (query) => (query.state.data?.is_open ? 1_000 : false),
  });
  const windowOpen = windowQuery.data?.is_open === true;

  async function submit() {
    if (!selected || state === 'submitting' || state === 'submitted') return;
    setState('submitting');
    setError('');
    try {
      await submitPrediction(match.id, {
        cycle_number: cycleNumber,
        innings,
        over,
        bucket: selected,
      });
      setState('submitted');
    } catch (cause) {
      setState('failed');
      setError(
        cause instanceof ApiError
          ? cause.message
          : 'Prediction could not be submitted. Please try again.',
      );
      if (cause instanceof ApiError && cause.status === 409) {
        void windowQuery.refetch();
      }
    }
  }

  return (
    <section className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5" aria-labelledby="prediction-title">
      <h2 id="prediction-title" className="text-lg font-semibold text-slate-50">
        Predict runs this over
      </h2>
      <p className="mt-1 text-sm text-slate-400">
        Cycle {cycleNumber} · Innings {innings} · Over {over}
      </p>
      {localWindowClosedReason ? (
        <p className="mt-3 text-sm text-amber-300" role="status">
          Prediction window locked: {localWindowClosedReason}
        </p>
      ) : windowQuery.isPending ? (
        <p className="mt-3 text-sm text-slate-400" role="status">Checking prediction window…</p>
      ) : windowQuery.isError ? (
        <p className="mt-3 text-sm text-rose-300" role="alert">
          Unable to verify whether predictions are open. Submission is disabled.
        </p>
      ) : windowOpen ? (
        <p className="mt-3 text-sm text-emerald-300" role="status">Prediction window open</p>
      ) : (
        <p className="mt-3 text-sm text-amber-300" role="status">
          Prediction window locked: {windowQuery.data?.reason ?? 'This match has no active over.'}
        </p>
      )}
      {!user ? (
        <p className="mt-4 text-sm text-slate-300">
          <Link className="text-emerald-300 underline" to="/login">Log in</Link> to submit a prediction.
        </p>
      ) : user.role !== 'fan' ? (
        <p className="mt-4 text-sm text-slate-400">Predictions are available to fan accounts.</p>
      ) : state === 'submitted' ? (
        <p className="mt-4 text-sm text-emerald-300" role="status">Prediction submitted.</p>
      ) : !windowOpen ? null : (
        <>
          <div className="mt-4 grid grid-cols-3 gap-2" role="group" aria-label="Predicted runs">
            {BUCKETS.map((bucket) => (
              <button
                key={bucket}
                type="button"
                aria-pressed={selected === bucket}
                disabled={!windowOpen || state === 'submitting'}
                onClick={() => setSelected(bucket)}
                className={`rounded-lg border px-3 py-2 text-sm font-medium ${selected === bucket ? 'border-emerald-400 bg-emerald-400/15 text-emerald-200' : 'border-slate-700 text-slate-200'}`}
              >
                {bucket}
              </button>
            ))}
          </div>
          <button
            type="button"
            disabled={!selected || !windowOpen || state === 'submitting'}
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
