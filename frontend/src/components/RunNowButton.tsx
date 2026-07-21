"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { api, ApiError, Run } from "@/lib/api";
import { Button, Spinner } from "./ui";

export function RunNowButton({ onFinished }: { onFinished?: (run: Run) => void }) {
  const [running, setRunning] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const timer = useRef<ReturnType<typeof setInterval> | null>(null);

  const stopPolling = useCallback(() => {
    if (timer.current) {
      clearInterval(timer.current);
      timer.current = null;
    }
  }, []);

  useEffect(() => stopPolling, [stopPolling]);

  const poll = useCallback(
    (runId: string) => {
      timer.current = setInterval(async () => {
        try {
          const run = await api.runStatus(runId);
          if (run.status !== "running") {
            stopPolling();
            setRunning(false);
            if (run.status === "failed") setError(run.error ?? "Run failed.");
            onFinished?.(run);
          }
        } catch {
          stopPolling();
          setRunning(false);
        }
      }, 2000);
    },
    [onFinished, stopPolling],
  );

  const trigger = async () => {
    setError(null);
    setRunning(true);
    try {
      const run = await api.triggerRun();
      poll(run.id);
    } catch (err) {
      setRunning(false);
      if (err instanceof ApiError && err.status === 409) {
        setError("A run is already in progress.");
      } else {
        setError(err instanceof Error ? err.message : "Could not start run.");
      }
    }
  };

  return (
    <div className="flex items-center gap-3">
      {error && <span className="text-xs text-danger">{error}</span>}
      <Button onClick={trigger} disabled={running}>
        {running ? (
          <>
            <Spinner /> Hunting…
          </>
        ) : (
          <>
            <svg width="15" height="15" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
              <path d="M5 3l14 9-14 9V3z" />
            </svg>
            Run now
          </>
        )}
      </Button>
    </div>
  );
}
