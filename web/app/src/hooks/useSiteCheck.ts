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
  /** Change the site and drop the previous result and error. */
  chooseSite: (site: SiteInput) => void;
  /** Remove the site, its result and the error; back to the initial state. */
  clearSite: () => void;
  showError: (error: ApiErrorBody) => void;
  analyze: () => Promise<void>;
  downloadReport: (siteName: string) => Promise<void>;
}

/** Chosen site, its analysis and the PDF download. */
export function useSiteCheck(apiUrl: string): SiteCheck {
  const [site, setSite] = useState<SiteInput | null>(null);
  const [result, setResult] = useState<SiteCheckResult | null>(null);
  const [error, setError] = useState<ApiErrorBody | null>(null);
  const [status, setStatus] = useState<Status>("idle");
  // Each new site invalidates the answers still on their way.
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
      // The PDF of a site that was already changed or cleared is dropped.
      if (version !== siteVersion.current) return;
      setStatus("idle");
      if (outcome.ok) saveBlob(outcome.blob, outcome.fileName);
      else setError(outcome.error);
    },
    [site, apiUrl],
  );

  return { site, result, error, status, chooseSite, clearSite, showError, analyze, downloadReport };
}
