interface PlaceholderPageProps {
  title: string;
  description: string;
  note?: string;
}

export function PlaceholderPage({ title, description, note }: PlaceholderPageProps) {
  return (
    <section className="rounded-xl border border-slate-800 bg-slate-900/60 p-6">
      <h1 className="text-xl font-semibold tracking-tight text-slate-50">{title}</h1>
      <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-300">{description}</p>
      {note ? (
        <p className="mt-4 rounded-lg border border-slate-800 bg-slate-950/60 px-3 py-2 text-xs text-slate-400">
          {note}
        </p>
      ) : null}
    </section>
  );
}
