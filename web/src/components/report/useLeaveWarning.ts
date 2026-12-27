"use client";

import { useEffect } from "react";

const MESSAGE = "Leave this page? Your edits aren't saved anywhere.";

/* Fixes live only on this screen. While there are any, closing or reloading
   the tab asks first, and so does a link to another page of the site. The
   logo has its own confirm dialog (data-home), so it's left alone here. */
export function useLeaveWarning(active: boolean) {
  useEffect(() => {
    if (!active) return;

    function onBeforeUnload(event: BeforeUnloadEvent) {
      event.preventDefault();
      event.returnValue = ""; // older browsers need it set
    }

    function onClick(event: MouseEvent) {
      if (event.defaultPrevented || event.button !== 0) return;
      if (event.metaKey || event.ctrlKey || event.shiftKey || event.altKey)
        return; // opens a new tab: nothing is lost
      const link = (event.target as Element | null)?.closest("a");
      if (!link || link.target === "_blank" || link.hasAttribute("data-home"))
        return;
      const url = new URL(link.href, window.location.href);
      if (url.origin !== window.location.origin) return; // unload covers it
      if (url.pathname === window.location.pathname) return;
      if (!window.confirm(MESSAGE)) event.preventDefault();
    }

    window.addEventListener("beforeunload", onBeforeUnload);
    document.addEventListener("click", onClick, true);
    return () => {
      window.removeEventListener("beforeunload", onBeforeUnload);
      document.removeEventListener("click", onClick, true);
    };
  }, [active]);
}
