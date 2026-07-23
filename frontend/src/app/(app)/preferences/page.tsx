"use client";

import { useEffect, useState } from "react";
import { api, Preferences } from "@/lib/api";
import { Button, Spinner } from "@/components/ui";

const LIST_FIELDS: { key: keyof Preferences; label: string; hint?: string }[] = [
  { key: "search_queries", label: "Search queries", hint: "What the agent types into web search. One per line." },
  { key: "titles", label: "Target job titles", hint: "A close title adds 30 points." },
  { key: "required_skills", label: "Required skills", hint: "Each match adds 15 points." },
  { key: "nice_to_have_skills", label: "Nice-to-have skills", hint: "Each match adds 5 points." },
  { key: "avoid_keywords", label: "Avoid keywords", hint: "Any match rejects the job outright." },
  { key: "locations", label: "Locations", hint: "A match adds 20 points." },
  { key: "seed_urls", label: "Seed URLs", hint: "Pages to scrape when web search finds nothing." },
];

export default function PreferencesPage() {
  const [prefs, setPrefs] = useState<Preferences | null>(null);
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api.getPreferences().then(setPrefs);
  }, []);

  if (!prefs) return null;

  // Keep the raw typed text verbatim while editing — one entry per line. Trimming
  // and dropping blank lines here (on every keystroke) would delete a trailing
  // space the instant you type it, making spaces between words and new lines
  // impossible. The cleanup happens once, on save.
  const setList = (key: keyof Preferences, text: string) =>
    setPrefs({ ...prefs, [key]: text.split("\n") });

  const cleanList = (values: string[]) => values.map((line) => line.trim()).filter(Boolean);

  const save = async (event: React.FormEvent) => {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    setError(null);
    try {
      const payload: Preferences = {
        ...prefs,
        search_queries: cleanList(prefs.search_queries),
        titles: cleanList(prefs.titles),
        required_skills: cleanList(prefs.required_skills),
        nice_to_have_skills: cleanList(prefs.nice_to_have_skills),
        avoid_keywords: cleanList(prefs.avoid_keywords),
        locations: cleanList(prefs.locations),
        seed_urls: cleanList(prefs.seed_urls),
      };
      setPrefs(await api.updatePreferences(payload));
      setMessage("Saved");
      setTimeout(() => setMessage(null), 2500);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Save failed.");
    } finally {
      setBusy(false);
    }
  };

  const taCls =
    "w-full rounded-lg border border-line bg-surface px-3 py-2 font-mono text-[13px] text-ink outline-none transition placeholder:text-ink-3 focus:border-accent resize-y";

  return (
    <form onSubmit={save} className="flex max-w-3xl flex-col gap-6">
      <div className="flex flex-wrap items-end justify-between gap-4">
        <div>
          <h1 className="font-display text-2xl font-semibold text-ink">Preferences</h1>
          <p className="mt-1 text-sm text-ink-2">Tune what your agent looks for and how it scores what it finds.</p>
        </div>
        <div className="flex items-center gap-3">
          {message && <span className="text-sm font-medium text-good">{message}</span>}
          {error && <span className="text-sm text-danger">{error}</span>}
          <Button type="submit" disabled={busy}>
            {busy ? <Spinner /> : "Save changes"}
          </Button>
        </div>
      </div>

      <div className="grid gap-5 rounded-2xl border border-line bg-surface p-5 sm:grid-cols-2">
        {LIST_FIELDS.map((field) => (
          <label key={field.key} className="flex flex-col gap-1.5">
            <span className="text-sm font-medium text-ink">{field.label}</span>
            <textarea
              rows={4}
              value={(prefs[field.key] as string[]).join("\n")}
              onChange={(e) => setList(field.key, e.target.value)}
              className={taCls}
            />
            {field.hint && <span className="text-xs text-ink-3">{field.hint}</span>}
          </label>
        ))}
      </div>

      <div className="grid gap-5 rounded-2xl border border-line bg-surface p-5 sm:grid-cols-2">
        <label className="flex flex-col gap-1.5">
          <span className="text-sm font-medium text-ink">
            Minimum score · <span className="font-mono text-ink-2">{prefs.minimum_score}</span>
          </span>
          <input
            type="range"
            min={0}
            max={100}
            value={prefs.minimum_score}
            onChange={(e) => setPrefs({ ...prefs, minimum_score: Number(e.target.value) })}
            className="h-9 w-full accent-[var(--accent)]"
          />
          <span className="text-xs text-ink-3">Jobs below this final score don&apos;t count as matches.</span>
        </label>

        <label className="flex flex-col gap-1.5">
          <span className="text-sm font-medium text-ink">Email report to</span>
          <input
            type="email"
            value={prefs.email_to ?? ""}
            onChange={(e) => setPrefs({ ...prefs, email_to: e.target.value || null })}
            placeholder="leave empty to disable email"
            className="w-full rounded-lg border border-line bg-surface px-3 py-2 text-sm text-ink outline-none transition placeholder:text-ink-3 focus:border-accent"
          />
          <span className="text-xs text-ink-3">Sent after each run, if SMTP is configured on the server.</span>
        </label>
      </div>
    </form>
  );
}
