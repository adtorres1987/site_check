"use client";

import dynamic from "next/dynamic";
import { useMemo, useState } from "react";

import { AddressPanel } from "@/components/AddressPanel";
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
import { readSiteFile, type SiteOption } from "@/lib/upload";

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
  // Un archivo con varios features: el usuario elige cuál analizar.
  const [choices, setChoices] = useState<SiteOption[] | null>(null);
  const [chosenIndex, setChosenIndex] = useState<number | null>(null);
  const [place, setPlace] = useState<LngLat | null>(null);
  const layer = selectLayer(check.result, layerId);
  const zones = useMemo(() => (layer ? classFeatures(layer) : null), [layer]);

  function handleMapClick(lngLat: LngLat) {
    if (drawing.isDrawing) drawing.addVertex(lngLat);
  }

  function offerChoices(next: SiteOption[] | null) {
    setChoices(next);
    setChosenIndex(null);
  }

  function handleFinish() {
    const polygon = drawing.finish();
    if (!polygon) return;
    offerChoices(null);
    check.chooseSite(siteFromPolygon(polygon));
  }

  function handleClear() {
    drawing.cancel();
    offerChoices(null);
    check.clearSite();
    setLayerId(null);
  }

  async function handleUpload(file: File) {
    drawing.cancel();
    const outcome = await readSiteFile(file);
    if (!outcome.ok) {
      check.showError(outcome.error);
    } else if (outcome.options.length === 1) {
      offerChoices(null);
      check.chooseSite(outcome.options[0].site);
    } else {
      offerChoices(outcome.options);
      check.clearSite();
    }
  }

  function handleChoose(index: number) {
    if (!choices?.[index]) return;
    setChosenIndex(index);
    check.chooseSite(choices[index].site);
  }

  return (
    <div className="layout">
      <aside className="sidebar">
        <header>
          <h1>Site Check</h1>
          <p>Fire and flood hazard screening for sites in San Bernardino County, CA.</p>
        </header>
        <AddressPanel apiUrl={API_URL} onLocate={(match) => setPlace([match.lon, match.lat])} />
        <SitePanel
          drawing={drawing}
          canClear={check.site !== null || check.error !== null || choices !== null}
          onFinish={handleFinish}
          onUpload={handleUpload}
          onClear={handleClear}
          choices={choices}
          chosenIndex={chosenIndex}
          onChoose={handleChoose}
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
        place={place}
        onMapClick={handleMapClick}
      />
    </div>
  );
}
