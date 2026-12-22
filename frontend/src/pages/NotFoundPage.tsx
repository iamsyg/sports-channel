import { Link } from 'react-router-dom';

export function NotFoundPage() {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <p className="text-xs font-medium uppercase tracking-wider text-emerald-400">404</p>
      <h1 className="mt-1 text-xl font-semibold tracking-tight text-slate-50">Page not found</h1>
      <p className="mt-2 text-sm text-slate-300">
        The route you requested does not exist in this application shell.
      </p>
      <Link
        to="/"
        className="mt-4 inline-flex items-center rounded-md bg-emerald-500 px-3 py-1.5 text-sm font-medium text-slate-950 transition-colors hover:bg-emerald-400"
      >
        Back to Home
      </Link>
    </section>
  );
}
