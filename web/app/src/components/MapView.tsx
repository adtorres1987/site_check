"use client";

import "maplibre-gl/dist/maplibre-gl.css";

import type { FeatureCollection } from "geojson";
import { useEffect, useRef } from "react";

import { useMapLibre } from "@/hooks/useMapLibre";
import { FIT_PADDING_PX, MAX_FIT_ZOOM } from "@/lib/config";
import { draftFeatures, type LngLat } from "@/lib/drawing";
import { boundsOf, outlineOf } from "@/lib/geometry";
import { setSourceData, SOURCES } from "@/lib/mapLayers";
import type { SiteGeometry } from "@/lib/types";

const DRAWING_CLASS = "drawing";

interface MapViewProps {
  draft: LngLat[];
  isDrawing: boolean;
  site: SiteGeometry | null;
  zones: FeatureCollection | null;
  onMapClick: (lngLat: LngLat) => void;
}

/** Mapa con el terreno, las zonas de la capa elegida y el dibujo en curso. */
export default function MapView({ draft, isDrawing, site, zones, onMapClick }: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const map = useMapLibre(container, onMapClick);

  useEffect(() => {
    if (map) setSourceData(map, SOURCES.draft, draftFeatures(draft));
  }, [map, draft]);

  useEffect(() => {
    if (map) setSourceData(map, SOURCES.zones, zones);
  }, [map, zones]);

  useEffect(() => {
    if (!map) return;
    setSourceData(map, SOURCES.site, site ? outlineOf(site) : null);
    if (site) map.fitBounds(boundsOf(site), { padding: FIT_PADDING_PX, maxZoom: MAX_FIT_ZOOM });
  }, [map, site]);

  useEffect(() => {
    if (!map) return;
    map.getCanvasContainer().classList.toggle(DRAWING_CLASS, isDrawing);
    if (isDrawing) map.doubleClickZoom.disable();
    else map.doubleClickZoom.enable();
  }, [map, isDrawing]);

  return <div ref={container} className="map" aria-label="Map" />;
}
