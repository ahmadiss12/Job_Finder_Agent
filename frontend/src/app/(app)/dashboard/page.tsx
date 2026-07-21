"use client";

import { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { api, JobMatch, Run } from "@/lib/api";
import { JobCard } from "@/components/JobCard";
import { RunNowButton } from "@/components/RunNowButton";
import { EmptyState, StatTile, StatusPill, relativeTime } from "@/components/ui";

export default function DashboardPage() {
  const [lastRun, setLastRun] = useState<Run | null>(null);
  const [topMatches, setTopMatches] = useState<JobMatch[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    const [runs, matches] = await Promise.all([api.listRuns(1), api.listJobs({ limit: 6, min_score: 1 })]);
    setLastRun(runs[0] ?? null);
    setTopMatches(matches);
    setLoading(false);
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  return (
    <div className="flex flex-col gap-8">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Dashboard</h1>
          <p className="mt-1 text-sm text-ink-2">
            Your agent searches the web, scrapes listings, and ranks them by keyword and meaning.
          </p>
        </div>
        <RunNowButton onFinished={load} />
      </div>

      <section className="rounded-2xl border border-line bg-surface p-5">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <span className="text-[11px] font-medium uppercase tracking-wider text-ink-3">Latest run</span>
            {lastRun && <StatusPill status={lastRun.status} />}
          </div>
          {lastRun && <span className="font-mono text-xs text-ink-3">{relativeTime(lastRun.started_at)}</span>}
        </div>

        <p className="mt-3 text-[15px] leading-relaxed text-ink">
          {loading
            ? "Loading…"
            : lastRun
              ? lastRun.message ?? lastRun.error ?? "Run completed."
              : "No runs yet. Press Run now to send your agent out for the first time."}
        </p>

        {lastRun && (
          <div className="mt-5 grid grid-cols-2 gap-3 sm:grid-cols-4">
            <StatTile label="Scraped" value={lastRun.scraped_count} />
            <StatTile label="New" value={lastRun.new_count} />
            <StatTile label="Matched" value={lastRun.matched_count} />
            <StatTile label="Trigger" value={lastRun.triggered_by} />
          </div>
        )}
      </section>

      <section className="flex flex-col gap-4">
        <div className="flex items-center justify-between">
          <h2 className="font-display text-lg font-semibold text-ink">Top matches</h2>
          <Link href="/jobs" className="text-sm font-medium text-accent hover:underline">
            Browse all
          </Link>
        </div>

        {loading ? null : topMatches.length === 0 ? (
          <EmptyState
            title="No matched jobs yet"
            hint="Check your search queries in Preferences, then run the agent. Matches above your minimum score show up here."
          />
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {topMatches.map((match) => (
              <JobCard key={match.id} match={match} />
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
