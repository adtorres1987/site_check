"use client";

import type { ChangeEvent } from "react";

import type { Drawing } from "@/hooks/useDrawing";
import { MIN_VERTICES } from "@/lib/drawing";

interface SitePanelProps {
  drawing: Drawing;
  /** Hay un terreno o un error que quitar. */
  canClear: boolean;
  onFinish: () => void;
  onUpload: (file: File) => void;
  onClear: () => void;
}

/** Elegir el terreno: dibujarlo en el mapa o subir un GeoJSON. */
export function SitePanel({ drawing, canClear, onFinish, onUpload, onClear }: SitePanelProps) {
  function handleFile(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    if (file) onUpload(file);
    event.target.value = "";
  }

  return (
    <section className="panel">
      <h2>1. Site</h2>
      {drawing.isDrawing ? (
        <>
          <p className="hint">
            Click on the map to add vertices ({drawing.vertices.length} so far, at least {MIN_VERTICES}).
          </p>
          <div className="buttons">
            <button type="button" onClick={onFinish} disabled={!drawing.canFinish}>
              Finish polygon
            </button>
            <button type="button" className="secondary" onClick={drawing.cancel}>
              Cancel
            </button>
          </div>
        </>
      ) : (
        <div className="buttons">
          <button type="button" onClick={drawing.start}>
            Draw on the map
          </button>
          <label className="button secondary">
            Upload GeoJSON
            <input type="file" accept=".geojson,.json,application/geo+json" onChange={handleFile} hidden />
          </label>
          {canClear && (
            <button type="button" className="secondary" onClick={onClear}>
              Clear site
            </button>
          )}
        </div>
      )}
    </section>
  );
}
