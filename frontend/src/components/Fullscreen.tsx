// Shared full-screen frame for the evidence views. The toggle lives in the toolbar above
// the views; in full screen the frame gets its own title bar with a Close button.
// Esc or a click on the dimmed backdrop also leaves full screen.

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
  title,
  children,
}: {
  fullscreen: boolean;
  onClose: () => void;
  title: string;
  children: ReactNode;
}) {
  if (!fullscreen) {
    return (
      <div className="relative h-full overflow-hidden rounded-xl border border-slate-200 bg-white">
        {children}
      </div>
    );
  }
  return (
    <>
      <div className="fixed inset-0 z-40 bg-slate-900/40" onClick={onClose} />
      <div className="fixed inset-4 z-50 flex flex-col overflow-hidden rounded-xl border border-slate-300 bg-white shadow-2xl">
        <div className="flex items-center border-b border-slate-200 px-4 py-2">
          <h2 className="text-sm font-semibold text-slate-900">{title}</h2>
          <button
            onClick={onClose}
            className="ml-auto rounded-lg border border-slate-300 bg-white px-2.5 py-1 text-xs text-slate-700 shadow-sm hover:bg-slate-50"
          >
            Close (Esc)
          </button>
        </div>
        <div className="relative min-h-0 flex-1">{children}</div>
      </div>
    </>
  );
}