"use client";

import { useEffect, useRef } from "react";
import Link from "next/link";
import type { Profile } from "@/lib/api";
import { ProfileQuestions } from "@/components/ProfileQuestions";
import { inlineAction, outlineButton } from "@/components/ui/styles";
import { HeroLint } from "./HeroLint";
import { UploadZone } from "./UploadZone";

/* The first screen: the headline, what you get, the upload box or the
   sample, and while a CV is being read, the two optional questions. */
export function Landing({
  parsing,
  error,
  profile,
  onProfileChange,
  onFile,
  onReject,
}: {
  parsing: string | null; // the file being read
  error: string | null;
  profile: Profile;
  onProfileChange: (next: Profile) => void;
  onFile: (file: File) => void;
  onReject: (message: string) => void;
}) {
  // The questions sit below the upload box, under the fold on a laptop,
  // so they're brought into view when reading starts.
  const parsingRef = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!parsing) return;
    parsingRef.current?.scrollIntoView({
      behavior: window.matchMedia("(prefers-reduced-motion: reduce)").matches
        ? "auto"
        : "smooth",
      block: "end",
    });
  }, [parsing]);

  return (
    <div className="mx-auto flex w-full max-w-2xl flex-1 flex-col justify-center pb-24">
      <header className="mb-8">
        <HeroLint />
        <p className="mt-4 text-ink-soft">
          It is built by a fellow engineer, for engineers. Read in memory. We
          don&apos;t store your CV.
        </p>
        <p className="mt-2 text-sm text-ink-faint">
          See what software reads, what to fix, what you could earn, and what a
          job will ask you. Free and open source (MIT).{" "}
          <Link href="/privacy#register" className={inlineAction}>
            who sees your CV
          </Link>
        </p>
      </header>

      <UploadZone onFile={onFile} onReject={onReject} disabled={!!parsing} />
      {!parsing && (
        <p className="mt-4 flex flex-wrap items-center gap-3 text-sm text-ink-faint">
          <Link href="/sample" className={outlineButton}>
            see a sample report
          </Link>
          no upload needed
        </p>
      )}

      {parsing && (
        <div ref={parsingRef} className="mt-8 scroll-mb-6">
          <div className="flex items-center gap-3">
            <span className="pulse-soft h-2 w-2 rounded-full bg-accent" />
            <p className="text-sm text-ink-soft">
              Reading <span className="font-mono text-ink">{parsing}</span>.
              About 30 seconds.
            </p>
          </div>
          <div className="mt-6 rounded-lg border border-line bg-surface p-5">
            <ProfileQuestions value={profile} onChange={onProfileChange} />
          </div>
        </div>
      )}

      {error && (
        <div className="mt-8 rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm text-ink">
          {error}
        </div>
      )}
    </div>
  );
}
