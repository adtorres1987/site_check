"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";

import { AnalyzePanel } from "@/components/AnalyzePanel";
import { ErrorNotice } from "@/components/ErrorNotice";
import { ResultPanel } from "@/components/ResultPanel";
import { SitePanel } from "@/components/SitePanel";
import { useDrawing } from "@/hooks/useDrawing";
import { useSiteCheck } from "@/hooks/useSiteCheck";
import { API_URL } from "@/lib/config";
import { type LngLat, siteFromPolygon } from "@/lib/drawing";
import { classFeatures } from "@/lib/hazardStyle";
import { selectLayer } from "@/lib/results";
import { readSiteFile } from "@/lib/upload";

// MapLibre usa `window`: el mapa solo se carga en el navegador.
const MapView = dynamic(() => import("@/components/MapView"), {
  ssr: false,
  loading: () => <div className="map loading">Loading map…</div>,
});

/** La página completa: panel lateral (terreno, análisis, resultado) y mapa. */
export function SiteCheckApp() {
  const drawing = useDrawing();
  const check = useSiteCheck(API_URL);
  const [layerId, setLayerId] = useState<string | null>(null);
  const layer = selectLayer(check.result, layerId);
  const zones = useMemo(() => (layer ? classFeatures(layer) : null), [layer]);

  function handleMapClick(lngLat: LngLat) {
    if (drawing.isDrawing) drawing.addVertex(lngLat);
  }

  function handleFinish() {
    const polygon = drawing.finish();
    if (polygon) check.chooseSite(siteFromPolygon(polygon));
  }

  function handleClear() {
    drawing.cancel();
    check.clearSite();
    setLayerId(null);
  }

  async function handleUpload(file: File) {
    drawing.cancel();
    const outcome = await readSiteFile(file);
    if (outcome.ok) check.chooseSite(outcome.site);
    else check.showError(outcome.error);
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <header>
          <h1>Site Check</h1>
          <p>Fire and flood hazard screening for sites in San Bernardino County, CA.</p>
        </header>
        <SitePanel
          drawing={drawing}
          canClear={check.site !== null || check.error !== null}
          onFinish={handleFinish}
          onUpload={handleUpload}
          onClear={handleClear}
        />
        <AnalyzePanel
          hasSite={check.site !== null}
          hasResult={check.result !== null}
          status={check.status}
          onAnalyze={check.analyze}
          onDownload={check.downloadReport}
        />
        {check.error && <ErrorNotice error={check.error} />}
        {check.result && (
          <ResultPanel result={check.result} selectedLayerId={layer?.layer_id ?? null} onSelectLayer={setLayerId} />
        )}
      </aside>
      <MapView
        draft={drawing.vertices}
        isDrawing={drawing.isDrawing}
        site={check.result?.site ?? check.site?.preview ?? null}
        zones={zones}
        onMapClick={handleMapClick}
      />
    </div>
  );
}
