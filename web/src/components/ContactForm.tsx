"use client";

import { useState } from "react";
import { ApiError, sendFeedback } from "@/lib/api";

/* The contact form. Sending is the only state that matters, so it reports
   exactly three: idle, sending, and what happened. A failure names the mail
   address instead of pretending the message went somewhere. */

const EMAIL = "bilgedemirkaya07@gmail.com";

const field =
  "w-full rounded-md border border-line bg-surface px-3 py-2 font-mono text-sm text-ink placeholder:text-ink-faint focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";
const label = "mb-1 block font-mono text-xs tracking-[0.02em] text-ink-faint";

export function ContactForm() {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [message, setMessage] = useState("");
  const [trap, setTrap] = useState("");
  const [state, setState] = useState<
    | { status: "idle" }
    | { status: "sending" }
    | { status: "sent" }
    | { status: "error"; message: string }
  >({ status: "idle" });

  async function submit(event: React.FormEvent) {
    event.preventDefault();
    setState({ status: "sending" });
    try {
      await sendFeedback({ name, email, message, trap });
      setState({ status: "sent" });
      setName("");
      setEmail("");
      setMessage("");
    } catch (err) {
      setState({
        status: "error",
        message:
          err instanceof ApiError
            ? err.message
            : "The message couldn't be sent. Mail us directly instead.",
      });
    }
  }

  if (state.status === "sent") {
    return (
      <div className="rounded-md border border-good/40 bg-good/8 px-4 py-3">
        <p className="font-mono text-sm text-ink">Sent. Thank you.</p>
        <p className="mt-1 text-sm leading-relaxed text-ink-soft">
          We read everything and reply to most of it.
        </p>
      </div>
    );
  }

  const sending = state.status === "sending";
  return (
    <form onSubmit={submit} className="space-y-4">
      <div className="grid gap-4 sm:grid-cols-2">
        <div>
          <label className={label} htmlFor="contact-name">
            your name
          </label>
          <input
            id="contact-name"
            value={name}
            onChange={(e) => setName(e.target.value)}
            required
            maxLength={200}
            autoComplete="name"
            className={field}
          />
        </div>
        <div>
          <label className={label} htmlFor="contact-email">
            your email
          </label>
          <input
            id="contact-email"
            type="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            required
            maxLength={200}
            autoComplete="email"
            className={field}
          />
        </div>
      </div>

      <div>
        <label className={label} htmlFor="contact-message">
          message
        </label>
        <textarea
          id="contact-message"
          value={message}
          onChange={(e) => setMessage(e.target.value)}
          required
          minLength={10}
          maxLength={4000}
          rows={6}
          placeholder="A check that got it wrong, a part of your CV the software misread, a score that looks wrong."
          className={`${field} leading-relaxed`}
        />
      </div>

      {/* Bots fill hidden fields; people never see this one. */}
      <input
        type="text"
        name="website"
        value={trap}
        onChange={(e) => setTrap(e.target.value)}
        tabIndex={-1}
        autoComplete="off"
        aria-hidden
        className="hidden"
      />

      <div className="flex flex-wrap items-center gap-4">
        <button
          type="submit"
          disabled={sending}
          className="shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent transition-colors duration-120 ease-out hover:bg-accent/10 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50"
        >
          {sending ? "sending…" : "send"}
        </button>
        <p className="font-mono text-xs text-ink-faint">
          or mail{" "}
          <a
            href={`mailto:${EMAIL}?subject=Cvlinter%20feedback`}
            className="text-accent hover:text-accent-hover"
          >
            {EMAIL}
          </a>
        </p>
      </div>

      {state.status === "error" && (
        <p className="rounded-md border border-error/40 bg-error/8 px-4 py-3 text-sm leading-relaxed text-ink">
          {state.message}
        </p>
      )}
    </form>
  );
}
