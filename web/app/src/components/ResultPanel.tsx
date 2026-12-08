import { LayerCard } from "@/components/LayerCard";
import { NOTICES } from "@/lib/config";
import { formatAcres } from "@/lib/format";
import type { SiteCheckResult } from "@/lib/types";

interface ResultPanelProps {
  result: SiteCheckResult;
  selectedLayerId: string | null;
  onSelectLayer: (layerId: string) => void;
}

/** Resultado del análisis, capa por capa; la capa elegida se pinta en el mapa. */
export function ResultPanel({ result, selectedLayerId, onSelectLayer }: ResultPanelProps) {
  return (
    <section className="panel">
      <h2>3. Result</h2>
      <p className="meta">
        {result.region} · site area {formatAcres(result.site_area_m2)}
      </p>
      {result.layers.map((layer) => (
        <LayerCard
          key={layer.layer_id}
          layer={layer}
          selected={layer.layer_id === selectedLayerId}
          onSelect={() => onSelectLayer(layer.layer_id)}
        />
      ))}
      {NOTICES.map((notice) => (
        <p key={notice} className="notice">
          {notice}
        </p>
      ))}
    </section>
  );
}
