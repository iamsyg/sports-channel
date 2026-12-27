import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Link } from 'react-router-dom';
import { ServiceStatusIndicator } from '../components/ServiceStatusIndicator';
import {
  NEWS_CATEGORIES,
  SPORTS_NEWS_ITEMS,
  type NewsCategory,
  type SportsNewsItem,
} from '../data/sportsNews';
import { fetchMatches } from '../lib/matchApi';

function NewsCard({
  item,
  onSelect,
}: {
  item: SportsNewsItem;
  onSelect: (article: SportsNewsItem) => void;
}) {
  return (
    <article className="flex flex-col justify-between rounded-xl border border-slate-800 bg-slate-900/60 p-5 transition-colors hover:border-emerald-500/70">
      <div>
        <div className="flex items-center justify-between gap-2 text-[11px]">
          <span className="rounded-full border border-emerald-800/70 bg-emerald-950/50 px-2.5 py-0.5 font-semibold text-emerald-300">
            {item.category}
          </span>
          <span className="text-slate-400">{item.publishedAt}</span>
        </div>
        <h3 className="mt-3 text-base font-semibold leading-snug text-slate-50">{item.title}</h3>
        <p className="mt-2 text-sm leading-relaxed text-slate-300">{item.excerpt}</p>
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-slate-800/80 pt-3 text-xs text-slate-400">
        <span>
          {item.source} · {item.readTime}
        </span>
        <button
          type="button"
          onClick={() => onSelect(item)}
          className="font-medium text-emerald-300 hover:text-emerald-200 hover:underline"
        >
          Read story
        </button>
      </div>
    </article>
  );
}

export function HomePage() {
  const [category, setCategory] = useState<NewsCategory>('All');
  const [selectedArticle, setSelectedArticle] = useState<SportsNewsItem | null>(null);
  const matches = useQuery({
    queryKey: ['matches'],
    queryFn: fetchMatches,
    retry: 0,
  });

  const liveMatch = matches.data?.find((match) => match.status === 'live') ?? matches.data?.[0];

  const filteredNews =
    category === 'All'
      ? SPORTS_NEWS_ITEMS
      : SPORTS_NEWS_ITEMS.filter((item) => item.category === category);

  const featured =
    filteredNews.find((item) => item.featured) ?? (filteredNews.length > 0 ? filteredNews[0] : null);
  const secondaryNews = featured ? filteredNews.filter((item) => item.id !== featured.id) : [];

  return (
    <div className="space-y-6">
      {/* Hero + Live Match Highlight */}
      <section className="grid gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-6 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-center">
        <div>
          <p className="text-xs font-semibold uppercase tracking-wider text-emerald-300">
            Krikbuzz Live Match Centre
          </p>
          <h1 className="mt-2 text-2xl font-semibold tracking-tight text-slate-50 sm:text-3xl">
            Live cricket scores, predictions, and sports headlines
          </h1>
          <p className="mt-2 max-w-2xl text-sm leading-relaxed text-slate-300">
            Follow ball-by-ball action, ask grounded match questions, compete on the leaderboard,
            and catch up on curated cricket and sports stories.
          </p>
          <div className="mt-4 flex flex-wrap gap-3">
            <Link
              to="/matches"
              className="inline-flex items-center rounded-md bg-emerald-500 px-4 py-2 text-sm font-semibold text-slate-950 transition-colors hover:bg-emerald-400"
            >
              Browse matches
            </Link>
            <Link
              to="/leaderboard"
              className="inline-flex items-center rounded-md border border-slate-700 px-4 py-2 text-sm font-medium text-slate-200 transition-colors hover:bg-slate-800"
            >
              View leaderboard
            </Link>
          </div>
          <ServiceStatusIndicator />
        </div>

        {liveMatch ? (
          <Link
            to={`/matches/${liveMatch.id}`}
            className="block rounded-xl border border-emerald-800/60 bg-slate-950/70 p-4 transition-colors hover:border-emerald-500"
          >
            <div className="flex items-center justify-between gap-2">
              <span className="inline-flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-emerald-300">
                {liveMatch.status === 'live' ? (
                  <span
                    className={`h-2 w-2 rounded-full ${
                      liveMatch.is_paused ? 'bg-amber-400' : 'animate-pulse bg-emerald-400'
                    }`}
                    aria-hidden="true"
                  />
                ) : null}
                {liveMatch.is_demo ? 'DEMO · ' : ''}
                {liveMatch.status === 'live' && liveMatch.is_paused ? 'Paused' : liveMatch.status}
              </span>
              <span className="text-[11px] text-slate-400">
                {liveMatch.overs_per_innings} ov
              </span>
            </div>
            <h2 className="mt-2 text-base font-semibold text-slate-50">{liveMatch.title}</h2>
            <p className="mt-1 text-sm text-slate-300">
              {liveMatch.team_a} <span className="text-slate-500">vs</span> {liveMatch.team_b}
            </p>
            <p className="mt-3 text-xs font-medium text-emerald-300">Enter match centre →</p>
          </Link>
        ) : (
          <div className="rounded-xl border border-slate-800 bg-slate-950/60 p-4 text-sm text-slate-400">
            <p className="font-medium text-slate-200">Match centre ready</p>
            <p className="mt-1 text-xs">
              Head to Matches to follow live scores and ball-by-ball updates.
            </p>
          </div>
        )}
      </section>

      {/* Sports News Hub */}
      <section className="space-y-4" aria-labelledby="sports-news-heading">
        <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
          <div>
            <h2 id="sports-news-heading" className="text-xl font-semibold tracking-tight text-slate-50">
              Sports News
            </h2>
            <p className="mt-0.5 text-xs text-slate-400">
              Curated cricket analysis, tournament storylines, and wider sports briefs.
            </p>
          </div>

          <div
            role="tablist"
            aria-label="Filter sports news by category"
            className="flex flex-wrap gap-1.5"
          >
            {NEWS_CATEGORIES.map((item) => (
              <button
                key={item}
                role="tab"
                type="button"
                aria-selected={category === item}
                onClick={() => setCategory(item)}
                className={`rounded-full border px-3 py-1 text-xs font-medium transition-colors ${
                  category === item
                    ? 'border-emerald-500 bg-emerald-500 text-slate-950'
                    : 'border-slate-700 bg-slate-900/60 text-slate-300 hover:border-slate-500 hover:text-slate-100'
                }`}
              >
                {item}
              </button>
            ))}
          </div>
        </div>

        {featured ? (
          <article className="rounded-xl border border-slate-800 bg-gradient-to-br from-slate-900 to-slate-950 p-6">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
                Featured · {featured.category}
              </span>
              <span className="text-slate-400">
                {featured.publishedAt} · {featured.readTime}
              </span>
            </div>
            <h3 className="mt-3 max-w-3xl text-xl font-semibold leading-snug text-slate-50 sm:text-2xl">
              {featured.title}
            </h3>
            <p className="mt-2 max-w-3xl text-sm leading-relaxed text-slate-300">
              {featured.excerpt}
            </p>
            <div className="mt-4 flex flex-wrap items-center justify-between gap-3 text-xs text-slate-400">
              <span>Source: {featured.source}</span>
              <button
                type="button"
                onClick={() => setSelectedArticle(featured)}
                className="rounded-md border border-emerald-700 px-3 py-1.5 text-xs font-semibold text-emerald-200 transition-colors hover:bg-emerald-950/60"
              >
                Read full story
              </button>
            </div>
          </article>
        ) : null}

        {secondaryNews.length > 0 ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {secondaryNews.map((item) => (
              <NewsCard key={item.id} item={item} onSelect={setSelectedArticle} />
            ))}
          </div>
        ) : null}
      </section>

      {/* Article Reader Modal */}
      {selectedArticle ? (
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/80 p-4 backdrop-blur-sm"
          role="dialog"
          aria-modal="true"
          aria-labelledby="news-modal-title"
          onClick={() => setSelectedArticle(null)}
        >
          <div
            className="max-h-[85vh] w-full max-w-2xl overflow-y-auto rounded-xl border border-slate-700 bg-slate-900 p-6 shadow-xl"
            onClick={(event) => event.stopPropagation()}
          >
            <div className="flex items-start justify-between gap-4">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="rounded-full bg-emerald-500/15 px-2.5 py-0.5 font-semibold text-emerald-300">
                  {selectedArticle.category}
                </span>
                <span className="text-slate-400">
                  {selectedArticle.publishedAt} · {selectedArticle.readTime}
                </span>
              </div>
              <button
                type="button"
                onClick={() => setSelectedArticle(null)}
                className="rounded-md border border-slate-700 px-2.5 py-1 text-xs font-medium text-slate-200 hover:bg-slate-800"
              >
                Close
              </button>
            </div>
            <h2 id="news-modal-title" className="mt-3 text-xl font-semibold text-slate-50">
              {selectedArticle.title}
            </h2>
            <p className="mt-1 text-xs text-slate-400">By {selectedArticle.source}</p>
            <div className="mt-4 space-y-3 text-sm leading-relaxed text-slate-200">
              {selectedArticle.body.map((paragraph, index) => (
                <p key={index}>{paragraph}</p>
              ))}
            </div>
          </div>
        </div>
      ) : null}
    </div>
  );
}
