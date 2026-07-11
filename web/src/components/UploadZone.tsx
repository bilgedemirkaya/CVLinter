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
      onReject(`Unsupported file type "${extension}". Upload a PDF or DOCX.`);
      return;
    }
    if (file.size > MAX_FILE_SIZE) {
      onReject("File is larger than 10MB. Upload a smaller CV.");
      return;
    }
    onFile(file);
  }

  return (
    <div
      role="button"
      tabIndex={0}
      aria-label="Upload your CV"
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
      className={`w-full cursor-pointer rounded-lg border border-dashed px-8 py-14 text-center transition-colors
        ${dragging ? "border-indigo-500 bg-indigo-500/5" : "border-neutral-700 hover:border-neutral-500"}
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
      <p className="text-neutral-200">
        Drop your CV here, or <span className="text-indigo-400">browse</span>
      </p>
      <p className="mt-2 font-mono text-xs text-neutral-500">
        PDF or DOCX, up to 10MB
      </p>
    </div>
  );
}
