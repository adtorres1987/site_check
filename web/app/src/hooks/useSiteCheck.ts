"use client";

import { useCallback, useRef, useState } from "react";

import { analyzeSite, requestReport } from "@/lib/api";
import { saveBlob } from "@/lib/download";
import type { ApiErrorBody, SiteCheckResult, SiteInput } from "@/lib/types";

export type Status = "idle" | "analyzing" | "reporting";

export interface SiteCheck {
  site: SiteInput | null;
  result: SiteCheckResult | null;
  error: ApiErrorBody | null;
  status: Status;
  /** Cambia el terreno y descarta el resultado y el error anteriores. */
  chooseSite: (site: SiteInput) => void;
  /** Quita el terreno, su resultado y el error; vuelve al estado inicial. */
  clearSite: () => void;
  showError: (error: ApiErrorBody) => void;
  analyze: () => Promise<void>;
  downloadReport: (siteName: string) => Promise<void>;
}

/** Terreno elegido, su análisis y la descarga del PDF. */
export function useSiteCheck(apiUrl: string): SiteCheck {
  const [site, setSite] = useState<SiteInput | null>(null);
  const [result, setResult] = useState<SiteCheckResult | null>(null);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  // Cada terreno nuevo invalida las respuestas que aún estén en camino.
  const siteVersion = useRef(0);

  const replaceSite = useCallback((next: SiteInput | null) => {
    siteVersion.current += 1;
    setSite(next);
    setResult(null);
    setError(null);
    setStatus("idle");
  }, []);

  const chooseSite = useCallback((next: SiteInput) => replaceSite(next), [replaceSite]);
  const clearSite = useCallback(() => replaceSite(null), [replaceSite]);

  const showError = useCallback((next: ApiErrorBody) => {
    setError(next);
  }, []);

  const analyze = useCallback(async () => {
    if (site === null) return;
    const version = siteVersion.current;
    setStatus("analyzing");
    setError(null);
    const outcome = await analyzeSite(site.body, { apiUrl });
    if (version !== siteVersion.current) return;
    setStatus("idle");
    if (outcome.ok) setResult(outcome.result);
    else setError(outcome.error);
  }, [site, apiUrl]);

  const downloadReport = useCallback(
    async (siteName: string) => {
      if (site === null) return;
      const version = siteVersion.current;
      setStatus("reporting");
      const outcome = await requestReport(site.body, siteName, { apiUrl });
      // El PDF de un terreno que ya se cambió o se borró se descarta.
      if (version !== siteVersion.current) return;
      setStatus("idle");
      if (outcome.ok) saveBlob(outcome.blob, outcome.fileName);
      else setError(outcome.error);
    },
    [site, apiUrl],
  );

  return { site, result, error, status, chooseSite, clearSite, showError, analyze, downloadReport };
}
