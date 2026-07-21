"use client";

import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { api, Run } from "@/lib/api";
import { RunNowButton } from "@/components/RunNowButton";
import { EmptyState, StatusPill, formatDate } from "@/components/ui";

export default function HistoryPage() {
  const router = useRouter();
  const [runs, setRuns] = useState<Run[]>([]);
  const [loading, setLoading] = useState(true);

  const load = () =>
    api
      .listRuns(50)
      .then(setRuns)
      .finally(() => setLoading(false));

  useEffect(() => {
    load();
  }, []);

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Run history</h1>
          <p className="mt-1 text-sm text-ink-2">Every time your agent went out, and what it brought back.</p>
        </div>
        <RunNowButton onFinished={load} />
      </div>

      {loading ? null : runs.length === 0 ? (
        <EmptyState title="No runs yet" hint="Press Run now to start the first one." />
      ) : (
        <div className="overflow-hidden rounded-xl border border-line bg-surface">
          <div className="overflow-x-auto">
            <table className="w-full min-w-[680px] text-sm">
              <thead>
                <tr className="border-b border-line text-left text-[11px] uppercase tracking-wider text-ink-3">
                  <th className="px-4 py-3 font-medium">Started</th>
                  <th className="px-4 py-3 font-medium">Status</th>
                  <th className="px-4 py-3 font-medium">Summary</th>
                  <th className="px-4 py-3 text-right font-medium">Scraped</th>
                  <th className="px-4 py-3 text-right font-medium">New</th>
                  <th className="px-4 py-3 text-right font-medium">Matched</th>
                </tr>
              </thead>
              <tbody>
                {runs.map((run) => (
                  <tr
                    key={run.id}
                    onClick={() => router.push(`/history/${run.id}`)}
                    className="cursor-pointer border-b border-line transition last:border-0 hover:bg-surface-2"
                  >
                    <td className="whitespace-nowrap px-4 py-3 text-ink">{formatDate(run.started_at)}</td>
                    <td className="px-4 py-3">
                      <StatusPill status={run.status} />
                    </td>
                    <td className="max-w-[280px] truncate px-4 py-3 text-ink-2">
                      {run.message ?? run.error ?? "—"}
                    </td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">{run.scraped_count}</td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">{run.new_count}</td>
                    <td className="px-4 py-3 text-right font-mono tabular-nums text-ink">{run.matched_count}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </div>
  );
}
