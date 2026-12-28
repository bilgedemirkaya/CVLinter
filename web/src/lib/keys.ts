/* A shortcut key belongs to the page, not to text being typed. The CV lines
   are edited inside a shadow root, where `event.target` is retargeted to
   the host, so the check reads the real target from the event's path. */
export function isTyping(event: KeyboardEvent): boolean {
  const target = event.composedPath()[0] as HTMLElement | undefined;
  return (
    event.metaKey ||
    event.ctrlKey ||
    event.altKey ||
    target?.tagName === "INPUT" ||
    target?.tagName === "TEXTAREA" ||
    target?.tagName === "SELECT" ||
    !!target?.isContentEditable
  );
}
