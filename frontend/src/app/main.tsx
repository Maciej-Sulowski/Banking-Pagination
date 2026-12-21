import "./zod-config";

import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { App } from "./App";
import { createApp } from "./create-app";
import "./styles.css";

const container = document.getElementById("root");
if (!container) {
  throw new Error("Root element is missing from index.html");
}

const { queryClient, router } = createApp();

createRoot(container).render(
  <StrictMode>
    <App queryClient={queryClient} router={router} />
  </StrictMode>,
);
