import { Fragment } from "react";

import { LayerCard } from "@/components/LayerCard";
import { FIRE_LAYERS_NOTICE, NOTICES } from "@/lib/config";
import { formatAcres, formatCities } from "@/lib/format";
import { fireNoticeLayerId } from "@/lib/results";
import type { SiteCheckResult } from "@/lib/types";

interface ResultPanelProps {
  result: SiteCheckResult;
  selectedLayerId: string | null;
  onSelectLayer: (layerId: string) => void;
}

/** Resultado del análisis, capa por capa; la capa elegida se pinta en el mapa. */
export function ResultPanel({ result, selectedLayerId, onSelectLayer }: ResultPanelProps) {
  const fireNoticeBefore = fireNoticeLayerId(result);
  const cities = formatCities(result.jurisdictions);
  return (
    <section className="panel">
      <h2>3. Result</h2>
      <p className="meta">
        {result.region} · site area {formatAcres(result.site_area_m2)}
      </p>
      {cities && <p className="meta">City: {cities}</p>}
      {result.layers.map((layer) => (
        <Fragment key={layer.layer_id}>
          {layer.layer_id === fireNoticeBefore && <p className="notice">{FIRE_LAYERS_NOTICE}</p>}
          <LayerCard
            layer={layer}
            selected={layer.layer_id === selectedLayerId}
            onSelect={() => onSelectLayer(layer.layer_id)}
          />
        </Fragment>
      ))}
      {NOTICES.map((notice) => (
        <p key={notice} className="notice">
          {notice}
        </p>
      ))}
    </section>
  );
}
