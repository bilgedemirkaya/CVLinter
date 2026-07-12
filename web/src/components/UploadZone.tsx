"use client";

import { useRef, useState } from "react";

const ACCEPTED_EXTENSIONS = [".pdf", ".docx"];
const MAX_FILE_SIZE = 10 * 1024 * 1024;

interface UploadZoneProps {
  onFile: (file: File) => void;
  onReject: (reason: string) => void;
  disabled?: boolean;
}

export function UploadZone({ onFile, onReject, disabled }: UploadZoneProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [dragging, setDragging] = useState(false);

  function handleFile(file: File | undefined) {
    if (!file || disabled) return;
    const extension = file.name.slice(file.name.lastIndexOf(".")).toLowerCase();
    if (!ACCEPTED_EXTENSIONS.includes(extension)) {
      onReject(
        `That's a ${extension || "file without an extension"} — the parser reads PDF and DOCX. Export your CV as one of those and try again.`,
      );
      return;
    }
    if (file.size > MAX_FILE_SIZE) {
      onReject(
        "That file is over 10MB. A text-based CV is usually well under 1MB — large files are often image-heavy exports.",
      );
      return;
    }
    onFile(file);
  }

  return (
    <div
      role="button"
      tabIndex={0}
      aria-label="Upload your CV"
      data-kbd="upload"
      onClick={() => !disabled && inputRef.current?.click()}
      onKeyDown={(e) => {
        if ((e.key === "Enter" || e.key === " ") && !disabled) {
          e.preventDefault();
          inputRef.current?.click();
        }
      }}
      onDragOver={(e) => {
        e.preventDefault();
        if (!disabled) setDragging(true);
      }}
      onDragLeave={() => setDragging(false)}
      onDrop={(e) => {
        e.preventDefault();
        setDragging(false);
        handleFile(e.dataTransfer.files[0]);
      }}
      className={`w-full cursor-pointer rounded-lg border border-dashed px-8 py-14 text-center transition-colors duration-120 ease-out focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base
        ${dragging ? "border-accent bg-accent/10" : "border-line-strong hover:border-ink-faint"}
        ${disabled ? "pointer-events-none opacity-50" : ""}`}
    >
      <input
        ref={inputRef}
        type="file"
        accept=".pdf,.docx"
        className="hidden"
        onChange={(e) => {
          handleFile(e.target.files?.[0]);
          e.target.value = ""; // allow re-selecting the same file
        }}
      />
      <p className="mx-auto max-w-md text-ink-soft">
        Drop your CV. We&apos;ll show you exactly what an applicant tracking
        system extracts from it — including the parts it gets wrong.
      </p>
      <p className="mt-4 font-mono text-xs tracking-[0.02em] text-ink-faint">
        PDF or DOCX · up to 10MB ·{" "}
        <span className="text-accent">browse files</span>
      </p>
    </div>
  );
}
