"use client";

import "maplibre-gl/dist/maplibre-gl.css";

import type { FeatureCollection } from "geojson";
import maplibregl from "maplibre-gl";
import { useEffect, useRef } from "react";

import { type DrawHandlers, useDrawControl } from "@/hooks/useDrawControl";
import type { DrawState } from "@/hooks/useDrawing";
import { useMapLibre } from "@/hooks/useMapLibre";
import { ADDRESS_ZOOM, FIT_PADDING_PX, MAX_FIT_ZOOM } from "@/lib/config";
import type { LngLat } from "@/lib/drawing";
import { boundsOf, outlineOf } from "@/lib/geometry";
import { setSourceData, SOURCES } from "@/lib/mapLayers";
import type { SiteGeometry } from "@/lib/types";

const DRAWING_CLASS = "drawing";

interface MapViewProps {
  drawState: DrawState;
  drawHandlers: DrawHandlers;
  site: SiteGeometry | null;
  zones: FeatureCollection | null;
  /** Searched address: the map flies to it and marks it. */
  place: LngLat | null;
}

/** Map with the site, the zones of the chosen layer and the drawing in progress. */
export default function MapView({ drawState, drawHandlers, site, zones, place }: MapViewProps) {
  const container = useRef<HTMLDivElement>(null);
  const map = useMapLibre(container);
  useDrawControl(map, drawState, drawHandlers);

  useEffect(() => {
    if (map) setSourceData(map, SOURCES.zones, zones);
  }, [map, zones]);

  useEffect(() => {
    if (!map) return;
    setSourceData(map, SOURCES.site, site ? outlineOf(site) : null);
    if (site) map.fitBounds(boundsOf(site), { padding: FIT_PADDING_PX, maxZoom: MAX_FIT_ZOOM });
  }, [map, site]);

  useEffect(() => {
    if (!map || !place) return;
    map.flyTo({ center: place, zoom: ADDRESS_ZOOM });
    const marker = new maplibregl.Marker().setLngLat(place).addTo(map);
    return () => {
      marker.remove();
    };
  }, [map, place]);

  useEffect(() => {
    map?.getCanvasContainer().classList.toggle(DRAWING_CLASS, drawState !== "off");
  }, [map, drawState]);

  return <div ref={container} className="map" aria-label="Map" />;
}
