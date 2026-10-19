import React from "react";
import ReactDOM from "react-dom/client";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import "@/index.css";
import App from "@/App";

// Disable Create-React-App's red runtime error overlay. Handled promise
// rejections from axios interceptors still surface in the console (dev only)
// but never take over the screen. In production this module is a no-op.
if (process.env.NODE_ENV !== "production") {
  try {
    // eslint-disable-next-line global-require
    const overlay = require("react-error-overlay");
    if (overlay && typeof overlay.stopReportingRuntimeErrors === "function") {
      overlay.stopReportingRuntimeErrors();
    }
  } catch { /* module not installed in this build — safe to skip */ }
}

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 60_000,
      refetchOnWindowFocus: false,
    },
  },
});

const root = ReactDOM.createRoot(document.getElementById("root"));

// Kill-switch — unregister any legacy service workers and purge Cache
// Storage left behind by earlier builds served from this domain. Without
// this, a stale worker keeps serving an OLD copy of the site whenever the
// network flakes or a refresh races a reload.
if (typeof navigator !== "undefined" && "serviceWorker" in navigator) {
  navigator.serviceWorker.getRegistrations()
    .then((regs) => regs.forEach((r) => r.unregister()))
    .catch(() => {});
  if (window.caches && typeof caches.keys === "function") {
    caches.keys()
      .then((keys) => keys.forEach((k) => caches.delete(k)))
      .catch(() => {});
  }
}

root.render(
  <React.StrictMode>
    <QueryClientProvider client={queryClient}>
      <App />
    </QueryClientProvider>
  </React.StrictMode>,
);
