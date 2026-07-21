"use client";

import { useEffect, useState } from "react";
import { api, JobMatch, SemanticHit } from "@/lib/api";
import { JobCard } from "@/components/JobCard";
import { Button, EmptyState, Spinner, scoreTier } from "@/components/ui";

export default function JobsPage() {
  const [mode, setMode] = useState<"filter" | "semantic">("filter");

  const [q, setQ] = useState("");
  const [minScore, setMinScore] = useState(0);
  const [location, setLocation] = useState("");
  const [matches, setMatches] = useState<JobMatch[]>([]);

  const [semanticQuery, setSemanticQuery] = useState("");
  const [hits, setHits] = useState<SemanticHit[] | null>(null);

  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadFiltered = async () => {
    setBusy(true);
    setError(null);
    try {
      setMatches(await api.listJobs({ q: q || undefined, min_score: minScore, location: location || undefined }));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load jobs.");
    } finally {
      setBusy(false);
    }
  };

  const runSemantic = async (event: React.FormEvent) => {
    event.preventDefault();
    if (!semanticQuery.trim()) return;
    setBusy(true);
    setError(null);
    try {
      setHits(await api.semanticSearch(semanticQuery.trim()));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Semantic search failed.");
    } finally {
      setBusy(false);
    }
  };

  useEffect(() => {
    loadFiltered();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const inputCls =
    "rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink outline-none transition placeholder:text-ink-3 focus:border-accent";

  return (
    <div className="flex flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Jobs</h1>
          <p className="mt-1 text-sm text-ink-2">Everything your agent has collected, filtered or searched by meaning.</p>
        </div>
        <div className="flex gap-1 rounded-xl border border-line bg-surface p-1">
          {(["filter", "semantic"] as const).map((m) => (
            <button
              key={m}
              onClick={() => setMode(m)}
              className={`rounded-lg px-3 py-1.5 text-sm transition ${
                mode === m ? "bg-accent text-accent-ink font-medium" : "text-ink-2 hover:text-ink"
              }`}
            >
              {m === "filter" ? "My matches" : "Semantic search"}
            </button>
          ))}
        </div>
      </div>

      {mode === "filter" ? (
        <>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              loadFiltered();
            }}
            className="flex flex-wrap items-end gap-4 rounded-xl border border-line bg-surface p-4"
          >
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-medium uppercase tracking-wider text-ink-3">Keyword</span>
              <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="python, company…" className={`w-48 ${inputCls}`} />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-medium uppercase tracking-wider text-ink-3">
                Min score · <span className="font-mono text-ink-2">{minScore}</span>
              </span>
              <input type="range" min={0} max={100} value={minScore} onChange={(e) => setMinScore(Number(e.target.value))} className="h-9 w-40 accent-[var(--accent)]" />
            </label>
            <label className="flex flex-col gap-1.5">
              <span className="text-[11px] font-medium uppercase tracking-wider text-ink-3">Location</span>
              <input value={location} onChange={(e) => setLocation(e.target.value)} placeholder="Remote…" className={`w-36 ${inputCls}`} />
            </label>
            <Button type="submit" variant="subtle">
              {busy ? <Spinner /> : "Filter"}
            </Button>
          </form>

          {error && <p className="text-sm text-danger">{error}</p>}

          {matches.length === 0 && !busy ? (
            <EmptyState title="No jobs match these filters" hint="Try lowering the minimum score or clearing the keyword." />
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {matches.map((match) => (
                <JobCard key={match.id} match={match} />
              ))}
            </div>
          )}
        </>
      ) : (
        <>
          <div className="flex flex-col gap-2">
            <form onSubmit={runSemantic} className="flex gap-2">
              <input
                value={semanticQuery}
                onChange={(e) => setSemanticQuery(e.target.value)}
                placeholder="Describe what you want — e.g. backend work with AI and databases"
                className={`flex-1 ${inputCls} py-2.5`}
              />
              <Button type="submit" disabled={busy}>
                {busy ? <Spinner /> : "Search"}
              </Button>
            </form>
            <p className="text-xs text-ink-3">
              Ranks the whole catalog by meaning using Gemini embeddings and pgvector — not by matching words.
            </p>
          </div>

          {error && <p className="text-sm text-danger">{error}</p>}

          {hits &&
            (hits.length === 0 ? (
              <EmptyState title="Catalog is empty" hint="Run the agent first to collect jobs, then search them." />
            ) : (
              <div className="flex flex-col gap-2">
                {hits.map((hit) => {
                  const pct = Math.round(hit.similarity * 100);
                  const tier = hit.final_score !== null ? scoreTier(hit.final_score) : null;
                  return (
                    <div
                      key={hit.job.id}
                      className="flex items-center gap-4 rounded-xl border border-line bg-surface p-4 transition hover:border-line-2"
                    >
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-display text-[15px] font-semibold text-ink">{hit.job.title}</p>
                        <p className="truncate text-sm text-ink-2">
                          {hit.job.company} <span className="text-ink-3">· {hit.job.location}</span>
                        </p>
                      </div>
                      <div className="hidden w-32 shrink-0 flex-col gap-1 sm:flex">
                        <div className="flex justify-between font-mono text-[11px] text-ink-3">
                          <span>similarity</span>
                          <span className="tabular-nums text-ink-2">{hit.similarity.toFixed(2)}</span>
                        </div>
                        <div className="h-1.5 overflow-hidden rounded-full bg-line">
                          <div className="h-full rounded-full bg-accent" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                      {tier && (
                        <span className={`hidden shrink-0 rounded-md px-2 py-1 font-mono text-xs sm:inline ${tier.soft} ${tier.text}`}>
                          {hit.final_score}
                        </span>
                      )}
                      <a
                        href={hit.job.apply_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="shrink-0 text-sm font-medium text-accent hover:underline"
                      >
                        Apply
                      </a>
                    </div>
                  );
                })}
              </div>
            ))}
        </>
      )}
    </div>
  );
}
