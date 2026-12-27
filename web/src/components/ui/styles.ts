/* Class strings the site repeats. Tailwind utilities stay inline everywhere
   else; these are the few looks that must stay identical across pages. */

const focus =
  "focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-accent";
const fade = "transition-colors duration-120 ease-out";

// Filled accent button: the one main action on screen.
export const primaryButton = `shrink-0 rounded-md bg-accent px-4 py-2 font-mono text-sm font-medium text-white ${fade} hover:bg-accent-hover ${focus} focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50`;

// Outlined accent button: a real action that isn't the main one.
export const outlineButton = `shrink-0 rounded-md border border-accent px-4 py-2 font-mono text-sm font-medium text-accent ${fade} hover:bg-accent/10 ${focus} focus-visible:ring-offset-2 focus-visible:ring-offset-base disabled:pointer-events-none disabled:opacity-50`;

// The same, row-sized, for actions inside a list.
export const smallOutlineButton = `shrink-0 rounded-md border border-accent px-3 py-1 font-mono text-xs font-medium text-accent ${fade} hover:bg-accent/10 ${focus} disabled:pointer-events-none disabled:opacity-50`;

// Accent text that acts: "see a sample report", "change".
export const textAction = `font-mono text-xs tracking-[0.02em] text-accent ${fade} hover:text-accent-hover ${focus} disabled:pointer-events-none disabled:opacity-50`;

// Accent words inside a sentence: "details", "adjust", "how".
export const inlineAction = `text-accent ${fade} hover:text-accent-hover ${focus}`;

// Faint text that acts: "Reset", "undo", "close".
export const quietAction = `shrink-0 font-mono text-xs tracking-[0.02em] text-ink-faint ${fade} hover:text-ink-soft ${focus}`;

// Header and footer navigation.
export const navLink = `text-ink-soft ${fade} hover:text-ink ${focus}`;
export const footerLink = `${fade} hover:text-ink-soft ${focus}`;

// A small section label inside a panel: "Tailor your CV", "Reach out".
export const eyebrow =
  "font-mono text-xs uppercase tracking-[0.02em] text-ink-faint";
