"use client";

import Link from "next/link";
import type { ChangeEvent } from "react";

import type { Drawing } from "@/hooks/useDrawing";
import { MIN_VERTICES } from "@/lib/drawing";
import type { SiteOption } from "@/lib/upload";

interface SitePanelProps {
  drawing: Drawing;
  /** There is a site or an error to clear. */
  canClear: boolean;
  onFinish: () => void;
  onUpload: (file: File) => void;
  onClear: () => void;
  /** Features of the uploaded file when it has more than one; `null` if there is nothing to choose. */
  choices: SiteOption[] | null;
  chosenIndex: number | null;
  onChoose: (index: number) => void;
}

/** Choose the site: draw it on the map or upload a GeoJSON. */
export function SitePanel(props: SitePanelProps) {
  const { drawing, canClear, onFinish, onUpload, onClear, choices, chosenIndex, onChoose } = props;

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
            Click on the map to add vertices ({drawing.vertexCount} so far, at least {MIN_VERTICES}). To finish, click
            the first vertex, double-click the last one or press Enter. Esc cancels.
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
      {!drawing.isDrawing && (
        <p className="hint">
          <Link href="/help">How do I get a GeoJSON?</Link>
        </p>
      )}
      {choices && <FeatureChoice choices={choices} chosenIndex={chosenIndex} onChoose={onChoose} />}
    </section>
  );
}

interface FeatureChoiceProps {
  choices: SiteOption[];
  chosenIndex: number | null;
  onChoose: (index: number) => void;
}

/** Choose which feature of the file is analyzed. */
function FeatureChoice({ choices, chosenIndex, onChoose }: FeatureChoiceProps) {
  return (
    <div className="choice">
      <label htmlFor="site-feature">The file has {choices.length} features. Choose the one to analyze:</label>
      <select id="site-feature" value={chosenIndex ?? ""} onChange={(event) => onChoose(Number(event.target.value))}>
        <option value="" disabled>
          Choose a feature…
        </option>
        {choices.map((choice, index) => (
          <option key={index} value={index}>
            {choice.label}
          </option>
        ))}
      </select>
    </div>
  );
}
