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

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
