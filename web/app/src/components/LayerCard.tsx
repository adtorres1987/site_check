import { formatAcres, formatDate, formatPct } from "@/lib/format";
import { classColor } from "@/lib/hazardStyle";
import type { LayerResult } from "@/lib/types";

interface LayerCardProps {
  layer: LayerResult;
  selected: boolean;
  onSelect: () => void;
}

/** Resultado de una capa: % por clase, estado legal, fuente y fecha. */
export function LayerCard({ layer, selected, onSelect }: LayerCardProps) {
  return (
    <article className={selected ? "layer selected" : "layer"}>
      <label className="layer-title">
        <input type="radio" name="map-layer" checked={selected} onChange={onSelect} />
        <span>{layer.title}</span>
      </label>
      <p className="meta">
        {layer.publisher} · <span className="status">{layer.status}</span> · downloaded{" "}
        {formatDate(layer.downloaded_at)}
      </p>
      <table>
        <tbody>
          {layer.classes.map((share, index) => (
            <tr key={share.hazard_class}>
              <td>
                <span className="swatch" style={{ background: classColor(share.hazard_class, index) }} />
                {share.hazard_class}
              </td>
              <td className="number">{formatAcres(share.area_m2)}</td>
              <td className="number">{formatPct(share.pct)}</td>
            </tr>
          ))}
        </tbody>
      </table>
      {layer.notes && <p className="notes">{layer.notes}</p>}
      <p className="links">
        <a href={layer.info_url} target="_blank" rel="noreferrer">
          About this layer
        </a>{" "}
        ·{" "}
        <a href={layer.source_url} target="_blank" rel="noreferrer">
          Source
        </a>
      </p>
    </article>
  );
}
