"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useParams } from "next/navigation";
import { api, RunDetail } from "@/lib/api";
import { JobCard } from "@/components/JobCard";
import { EmptyState, StatTile, StatusPill, formatDate } from "@/components/ui";

export default function RunDetailPage() {
  const params = useParams<{ id: string }>();
  const [run, setRun] = useState<RunDetail | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .runDetail(params.id)
      .then(setRun)
      .catch((err) => setError(err instanceof Error ? err.message : "Failed to load run."));
  }, [params.id]);

  if (error) return <EmptyState title="Run not found" hint={error} />;
  if (!run) return null;

  return (
    <div className="flex flex-col gap-6">
      <div>
        <Link href="/history" className="inline-flex items-center gap-1 text-sm text-ink-2 hover:text-ink">
          <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M15 18l-6-6 6-6" />
          </svg>
          Run history
        </Link>
        <div className="mt-3 flex flex-wrap items-center gap-3">
          <h1 className="font-display text-2xl font-semibold text-ink">{formatDate(run.started_at)}</h1>
          <StatusPill status={run.status} />
        </div>
        {(run.message || run.error) && (
          <p className="mt-2 text-[15px] leading-relaxed text-ink-2">{run.message ?? run.error}</p>
        )}
      </div>

      <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <StatTile label="Scraped" value={run.scraped_count} />
        <StatTile label="New" value={run.new_count} />
        <StatTile label="Matched" value={run.matched_count} />
        <StatTile label="Finished" value={run.finished_at ? formatDate(run.finished_at) : "—"} />
      </div>

      {run.matches.length === 0 ? (
        <EmptyState
          title="No scored jobs in this run"
          hint="Either nothing new was found, or nothing cleared a score above zero."
        />
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {run.matches.map((match) => (
            <JobCard key={match.id} match={match} />
          ))}
        </div>
      )}
    </div>
  );
}
