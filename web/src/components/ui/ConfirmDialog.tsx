"use client";

import { useEffect, useRef } from "react";

/* A yes/no dialog for the one action that throws work away. Cancel is the
   focused default and Escape cancels, so the destructive path always takes
   a deliberate click. */

export function ConfirmDialog({
  title,
  message,
  confirmLabel,
  onConfirm,
  onCancel,
}: {
  title: string;
  message: string;
  confirmLabel: string;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  const cancelRef = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    cancelRef.current?.focus();
    function onKeyDown(event: KeyboardEvent) {
      if (event.key === "Escape") onCancel();
    }
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [onCancel]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-base/80 p-6"
      onClick={onCancel}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(event) => event.stopPropagation()}
        className="w-full max-w-md rounded-lg border border-line bg-surface p-6 shadow-lg"
      >
        <h2 className="font-mono text-sm font-medium text-ink">{title}</h2>
        <p className="mt-2 text-sm leading-relaxed text-ink-soft">{message}</p>
        <div className="mt-5 flex items-center justify-end gap-3">
          <button
            ref={cancelRef}
            onClick={onCancel}
            className="rounded-md border border-line-strong px-4 py-2 font-mono text-sm font-medium text-ink transition-colors duration-120 ease-out hover:bg-elevated focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            cancel
          </button>
          <button
            onClick={onConfirm}
            className="rounded-md border border-error px-4 py-2 font-mono text-sm font-medium text-error transition-colors duration-120 ease-out hover:bg-error/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent"
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}
