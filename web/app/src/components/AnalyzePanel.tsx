"use client";

import { useState } from "react";

import type { Status } from "@/hooks/useSiteCheck";

interface AnalyzePanelProps {
  hasSite: boolean;
  hasResult: boolean;
  status: Status;
  onAnalyze: () => void;
  onDownload: (siteName: string) => void;
}

/** Analizar el terreno y descargar el PDF, titulado con un nombre opcional (p. ej. el APN). */
export function AnalyzePanel({ hasSite, hasResult, status, onAnalyze, onDownload }: AnalyzePanelProps) {
  const [siteName, setSiteName] = useState("");
  const busy = status !== "idle";

  return (
    <section className="panel">
      <h2>2. Analysis</h2>
      <button type="button" onClick={onAnalyze} disabled={!hasSite || busy}>
        {status === "analyzing" ? "Analyzing…" : "Analyze site"}
      </button>
      {hasResult && (
        <div className="report">
          <label htmlFor="site-name">Name in the report (optional)</label>
          <input
            id="site-name"
            value={siteName}
            placeholder="e.g. APN 0297-141-19"
            onChange={(event) => setSiteName(event.target.value)}
          />
          <button type="button" onClick={() => onDownload(siteName)} disabled={busy}>
            {status === "reporting" ? "Preparing PDF…" : "Download PDF report"}
          </button>
        </div>
      )}
    </section>
  );
}
