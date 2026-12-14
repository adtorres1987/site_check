"use client";

import MapboxDraw from "@mapbox/mapbox-gl-draw";
import type { Feature, Polygon } from "geojson";
import type { Map as MapLibreMap } from "maplibre-gl";
import { useEffect, useEffectEvent, useState } from "react";

import type { DrawState } from "@/hooks/useDrawing";
import { DRAW_EVENTS, DRAW_MODES, DRAW_STYLES, drawnPolygon, placedVertexCount } from "@/lib/drawing";

// Draw only handles key presses on an element with its canvas class, which is named differently in MapLibre.
MapboxDraw.constants.classes.CANVAS = "maplibregl-canvas";

export interface DrawHandlers {
  onDrawn: (polygon: Polygon) => void;
  onEnded: () => void;
  onVertexCount: (count: number) => void;
}

/**
 * Add Mapbox GL Draw to the map and drive it from `state`.
 *
 * Draw keeps the polygon only while it is being drawn: once closed, it goes to `onDrawn` and the map shows it
 * with the app's own site layer.
 */
export function useDrawControl(map: MapLibreMap | null, state: DrawState, handlers: DrawHandlers): void {
  const draw = useDraw(map, handlers);
  const ended = useEffectEvent(() => handlers.onEnded());

  useEffect(() => {
    // Draw's API only works once it has been added to the map (see `useDraw`).
    if (!map) return;
    if (state === "drawing" && draw.getMode() !== DRAW_MODES.drawPolygon) {
      draw.changeMode(DRAW_MODES.drawPolygon);
    } else if (state === "finishing") {
      // Leaving the drawing mode closes the polygon and fires `draw.create`.
      draw.changeMode(DRAW_MODES.simpleSelect);
      ended();
    } else if (state === "off") {
      draw.deleteAll();
      draw.changeMode(DRAW_MODES.simpleSelect);
    }
  }, [map, draw, state]);
}

function useDraw(map: MapLibreMap | null, handlers: DrawHandlers): MapboxDraw {
  const [draw] = useState(
    () => new MapboxDraw({ displayControlsDefault: false, boxSelect: false, styles: DRAW_STYLES }),
  );
  const handleCreate = useEffectEvent((instance: MapboxDraw, features: Feature[]) => {
    instance.deleteAll();
    const polygon = drawnPolygon(features);
    if (polygon) handlers.onDrawn(polygon);
  });
  const handleModeChange = useEffectEvent((mode: string) => {
    if (mode !== DRAW_MODES.drawPolygon) handlers.onEnded();
  });
  const handleRender = useEffectEvent((instance: MapboxDraw) => {
    if (instance.getMode() === DRAW_MODES.drawPolygon) handlers.onVertexCount(placedVertexCount(instance.getAll()));
  });

  useEffect(() => {
    if (!map) return;
    const onCreate = (event: { features: Feature[] }) => handleCreate(draw, event.features);
    const onModeChange = (event: { mode: string }) => handleModeChange(event.mode);
    const onRender = () => handleRender(draw);
    map.addControl(draw);
    map.on(DRAW_EVENTS.create, onCreate);
    map.on(DRAW_EVENTS.modeChange, onModeChange);
    map.on(DRAW_EVENTS.render, onRender);
    return () => {
      map.off(DRAW_EVENTS.create, onCreate);
      map.off(DRAW_EVENTS.modeChange, onModeChange);
      map.off(DRAW_EVENTS.render, onRender);
      map.removeControl(draw);
    };
  }, [map, draw]);

  return draw;
}
