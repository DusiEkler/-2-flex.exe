// Renders text with the given quotes highlighted. Matching ignores case and extra spaces.

import type { ReactNode } from "react";

export interface QuoteMark {
  quote: string;
  isNew: boolean; // Added in the current revision: highlighted more strongly.
}

const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");

export function Highlight({ text, marks }: { text: string; marks: QuoteMark[] }) {
  const usable = marks.filter((m) => m.quote.trim().length > 2);
  if (usable.length === 0) return <>{text}</>;

  // Longest quotes first, so a short quote never splits a longer one.
  const sorted = [...usable].sort((a, b) => b.quote.length - a.quote.length);
  const pattern = new RegExp(
    `(${sorted.map((m) => escape(m.quote.trim()).replace(/\s+/g, "\\s+")).join("|")})`,
    "gi",
  );
  const normalize = (s: string) => s.replace(/\s+/g, " ").trim().toLowerCase();
  const isNew = new Map(sorted.map((m) => [normalize(m.quote), m.isNew]));

  const parts: ReactNode[] = text.split(pattern).map((part, i) => {
    if (i % 2 === 0) return part;
    const fresh = isNew.get(normalize(part)) ?? false;
    return (
      <mark
        key={i}
        className={fresh ? "rounded bg-emerald-200 px-0.5" : "rounded bg-amber-100 px-0.5"}
      >
        {part}
      </mark>
    );
  });
  return <>{parts}</>;
}