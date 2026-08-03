import type { Metadata } from "next";
import Link from "next/link";
import { ContactForm } from "@/components/ContactForm";

export const metadata: Metadata = {
  title: "Contact",
  description:
    "Send feedback on Cvlinter: a misfired check, a mangled parse, a rule that got your CV wrong.",
};

/* Feedback reaches a person: the form relays through our own API (see
   /privacy for the register) and the mail address stays visible as the
   fallback, because a form that goes nowhere is a fake success state. */

export default function ContactPage() {
  return (
    <main className="mx-auto w-full max-w-2xl flex-1 px-6 py-16">
      <h1 className="text-2xl font-semibold tracking-tight">Contact</h1>
      <p className="mt-3 leading-relaxed text-ink-soft">
        Built by an engineer and a working tech recruiter. Mail comes straight
        to us and we read all of it. A check that misfired is the most useful
        thing you can send.
      </p>
      <div className="mt-6">
        <ContactForm />
      </div>
      <p className="mt-8 text-sm leading-relaxed text-ink-faint">
        If you attach a CV so we can reproduce something, it goes no further
        than us: no dataset, no training. Redact it first if you like, a mangled
        parse is still reproducible with fake names. What the product itself
        keeps is on the{" "}
        <Link href="/privacy" className="text-accent hover:text-accent-hover">
          privacy page
        </Link>
        : nothing.
      </p>
    </main>
  );
}
