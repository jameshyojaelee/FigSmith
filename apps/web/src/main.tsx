import { StrictMode } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";
import { openTemplate, studio } from "./state/studio";
import { App } from "./ui/App";

// Deep links: ?template=<id> opens a starter template in this window (used when
// another window has unsaved edits); ?start=1 forces the first-launch chooser.
const params = new URLSearchParams(location.search);
const tpl = params.get("template");
if (tpl) openTemplate(tpl);
if (params.get("start") === "1") studio.set({ started: false });
if (params.get("start") === "0") studio.set({ started: true });

// Cookie-free Web Studio session ping (strictly browser-only on deployed OSI HTTPS origins)
try {
  const isTauri = "__TAURI_INTERNALS__" in window || "__TAURI__" in window;
  const host = window.location.hostname;
  const isDeployedWeb =
    window.location.protocol === "https:" &&
    (host === "jameshyojaelee.github.io" ||
      host === "openscienceinfra.com" ||
      host === "app.openscienceinfra.com");
  if (!isTauri && isDeployedWeb && !window.sessionStorage.getItem("osi:studio_open:figsmith")) {
    window.sessionStorage.setItem("osi:studio_open:figsmith", "1");
    void fetch("https://openscienceinfra.com/api/event", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ app: "figsmith", event: "studio_open", surface: "web-studio", detail: "web" }),
      keepalive: true,
    }).catch(() => {});
  }
} catch {
  /* ignore storage/network errors */
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
