"use client";

import maplibregl, { type Map as MapLibreMap } from "maplibre-gl";
import { type RefObject, useEffect, useState } from "react";

import { INITIAL_CENTER, INITIAL_ZOOM, MAP_STYLE_URL } from "@/lib/config";
import { addSiteCheckLayers } from "@/lib/mapLayers";

/**
 * Create the map inside `container` and return it once it has its layers.
 *
 * @param container Element where the map is drawn.
 */
export function useMapLibre(container: RefObject<HTMLDivElement | null>): MapLibreMap | null {
  const [map, setMap] = useState<MapLibreMap | null>(null);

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
    return () => {
      setMap(null);
      instance.remove();
    };
  }, [container]);

  return map;
}
