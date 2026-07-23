"use client";

import { JobMatch } from "@/lib/api";
import { ScoreMeter } from "./ui";

export function JobCard({ match }: { match: JobMatch }) {
  const job = match.job;
  const vetoed = match.reasons[0]?.toLowerCase().includes("avoid keyword");

  return (
    <div className="group flex flex-col gap-4 rounded-xl border border-line bg-surface p-5 transition hover:border-line-2 hover:shadow-[var(--shadow)]">
      <div className="flex flex-col gap-1">
        <h3 className="font-display text-[15px] font-semibold leading-snug text-ink">{job.title}</h3>
        <p className="text-sm text-ink-2">
          {job.company}
          <span className="text-ink-3"> · {job.location}</span>
        </p>
      </div>

      {vetoed ? (
        <div className="rounded-lg bg-danger-soft px-3 py-2 text-xs font-medium text-danger">
          Rejected — matched one of your avoid keywords
        </div>
      ) : (
        <ScoreMeter final={match.final_score} keyword={match.keyword_score} semantic={match.semantic_score} />
      )}

      {match.ai_summary && (
        <div className="rounded-lg border border-accent-soft bg-accent-soft/50 px-3 py-2.5">
          <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wide text-accent">
            <svg width="12" height="12" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9L12 3z" />
            </svg>
            AI match summary
          </div>
          <p className="mt-1.5 text-[13px] italic leading-snug text-ink-2">{match.ai_summary}</p>
        </div>
      )}

      {job.requirements.length > 0 && (
        <div className="flex flex-wrap gap-1.5">
          {job.requirements.slice(0, 6).map((req) => (
            <span
              key={req}
              className="rounded-md bg-surface-2 px-2 py-0.5 font-mono text-[11px] text-ink-2"
            >
              {req}
            </span>
          ))}
        </div>
      )}

      <div className="mt-auto flex items-center justify-between border-t border-line pt-3">
        <span className="font-mono text-xs text-ink-3">
          {job.salary !== "Not listed" ? job.salary : job.source}
        </span>
        <a
          href={job.apply_url}
          target="_blank"
          rel="noopener noreferrer"
          className="inline-flex items-center gap-1 text-sm font-medium text-accent transition hover:gap-1.5"
        >
          Apply
          <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
            <path d="M7 17L17 7M9 7h8v8" />
          </svg>
        </a>
      </div>
    </div>
  );
}
