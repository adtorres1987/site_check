"use client";

import maplibregl, { type Map as MapLibreMap } from "maplibre-gl";
import { type RefObject, useEffect, useEffectEvent, useState } from "react";

import { INITIAL_CENTER, INITIAL_ZOOM, MAP_STYLE_URL } from "@/lib/config";
import type { LngLat } from "@/lib/drawing";
import { addSiteCheckLayers } from "@/lib/mapLayers";

/**
 * Crea el mapa dentro de `container` y lo devuelve cuando ya tiene sus capas.
 *
 * @param container Elemento donde se dibuja el mapa.
 * @param onClick Recibe la posición de cada clic (se usa para dibujar).
 */
export function useMapLibre(
  container: RefObject<HTMLDivElement | null>,
  onClick: (lngLat: LngLat) => void,
): MapLibreMap | null {
  const [map, setMap] = useState<MapLibreMap | null>(null);
  const handleClick = useEffectEvent((lngLat: LngLat) => onClick(lngLat));

  useEffect(() => {
    if (container.current === null) return;
    const instance = new maplibregl.Map({
      container: container.current,
      style: MAP_STYLE_URL,
      center: INITIAL_CENTER,
      zoom: INITIAL_ZOOM,
    });
    instance.addControl(new maplibregl.NavigationControl(), "top-right");
    instance.on("load", () => {
      addSiteCheckLayers(instance);
      setMap(instance);
    });
    instance.on("click", (event) => handleClick([event.lngLat.lng, event.lngLat.lat]));
    return () => {
      setMap(null);
      instance.remove();
    };
  }, [container]);

  return map;
}
