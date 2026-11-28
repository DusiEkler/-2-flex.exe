// Shared full-screen frame for the evidence views. Esc, the Close button or a click
// on the dimmed backdrop leaves full screen.

import { type ReactNode, useEffect, useState } from "react";

export function useFullscreen() {
  const [fullscreen, setFullscreen] = useState(false);

  useEffect(() => {
    if (!fullscreen) return;
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && setFullscreen(false);
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [fullscreen]);

  return [fullscreen, setFullscreen] as const;
}

export function FullscreenFrame({
  fullscreen,
  onClose,
  children,
}: {
  fullscreen: boolean;
  onClose: () => void;
  children: ReactNode;
}) {
  return (
    <>
      {fullscreen && <div className="fixed inset-0 z-40 bg-slate-900/40" onClick={onClose} />}
      <div
        className={
          fullscreen
            ? "fixed inset-4 z-50 overflow-hidden rounded-xl border border-slate-300 bg-white shadow-2xl"
            : "relative h-full overflow-hidden rounded-xl border border-slate-200 bg-white"
        }
      >
        {children}
      </div>
    </>
  );
}

export function FullscreenButton({ fullscreen, onToggle }: { fullscreen: boolean; onToggle: () => void }) {
  return (
    <button
      onClick={onToggle}
      className="rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs font-normal text-slate-700 shadow-sm hover:bg-slate-50"
    >
      {fullscreen ? "Close (Esc)" : "⤢ Full screen"}
    </button>
  );
}