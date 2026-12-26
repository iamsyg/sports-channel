import { useEffect, useRef, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ApiError } from '../lib/apiClient';
import { useOptionalAuth } from '../lib/authContext';
import { fetchPredictionWindow, submitPrediction } from '../lib/predictionApi';
import type { PredictionBucket } from '../types/prediction';
import type { MatchSummary } from '../types/match';

const BUCKETS: PredictionBucket[] = ['0-5', '6-10', '11+'];

export function PredictionPanel({
  match,
}: {
  match: MatchSummary;
}) {
  const user = useOptionalAuth()?.user ?? null;
  const [selected, setSelected] = useState<PredictionBucket | null>(null);
  const [state, setState] = useState<'idle' | 'submitting' | 'submitted' | 'failed'>('idle');
  const [error, setError] = useState('');
  const windowQuery = useQuery({
    queryKey: ['match', match.id, 'prediction-window'],
    queryFn: () => fetchPredictionWindow(match.id),
    refetchInterval: (query) => (query.state.data?.is_open ? 1_000 : 3_000),
  });
  const target = windowQuery.data;
  const windowOpen = target?.is_open === true;
  const targetKey = target
    ? `${target.cycle_number}-${target.innings}-${target.over}`
    : 'pending';
  const targetKeyRef = useRef(targetKey);

  useEffect(() => {
    if (targetKeyRef.current !== targetKey) {
      targetKeyRef.current = targetKey;
      setSelected(null);
      setState((previous) => (previous === 'submitting' ? previous : 'idle'));
    }
  }, [targetKey]);

  async function submit() {
    if (
      !selected ||
      !target ||
      target.cycle_number === null ||
      target.innings === null ||
      target.over === null ||
      !windowOpen ||
      state === 'submitting' ||
      state === 'submitted'
    ) {
      return;
    }
    const requestedTargetKey = targetKey;
    setState('submitting');
    setError('');
    try {
      await submitPrediction(match.id, {
        cycle_number: target.cycle_number,
        innings: target.innings,
        over: target.over,
        bucket: selected,
      });
      setState(targetKeyRef.current === requestedTargetKey ? 'submitted' : 'idle');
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

  const targetText =
    target?.cycle_number !== null && target?.cycle_number !== undefined &&
    target.innings !== null && target.over !== null
      ? `Cycle ${target.cycle_number} · Innings ${target.innings} · Over ${target.over}`
      : 'No active prediction over';

  return (
    <section
      className="mt-5 rounded-xl border border-slate-800 bg-slate-900/60 p-5"
      aria-labelledby="prediction-title"
    >
      <h2 id="prediction-title" className="text-lg font-semibold text-slate-50">
        Predict runs for the next over
      </h2>
      <p className="mt-1 text-sm text-slate-400">Target: {targetText}</p>
      {windowQuery.isPending ? (
        <p className="mt-3 text-sm text-slate-400" role="status">
          Checking prediction window…
        </p>
      ) : windowQuery.isError ? (
        <p className="mt-3 text-sm text-rose-300" role="alert">
          Unable to verify whether predictions are open. Submission is disabled.
        </p>
      ) : windowOpen ? (
        <p className="mt-3 text-sm text-emerald-300" role="status">
          Prediction window open
        </p>
      ) : (
        <p className="mt-3 text-sm text-amber-300" role="status">
          Prediction window closed: {target?.reason ?? 'No upcoming over is available.'}
        </p>
      )}
      {!user ? (
        <p className="mt-4 text-sm text-slate-300">
          <Link className="text-emerald-300 underline" to="/login">
            Log in
          </Link>{' '}
          to submit a prediction.
        </p>
      ) : user.role !== 'fan' ? (
        <p className="mt-4 text-sm text-slate-400">Predictions are available to fan accounts.</p>
      ) : state === 'submitted' ? (
        <p className="mt-4 text-sm text-emerald-300" role="status">
          Prediction submitted.
        </p>
      ) : !windowOpen ? null : (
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
          {state === 'failed' ? (
            <p className="mt-2 text-sm text-rose-300" role="alert">
              {error}
            </p>
          ) : null}
        </>
      )}
    </section>
  );
}
