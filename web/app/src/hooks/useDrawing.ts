"use client";

import type { Polygon } from "geojson";
import { useCallback, useState } from "react";

import { canClose, closePolygon, type LngLat } from "@/lib/drawing";

export interface Drawing {
  vertices: LngLat[];
  isDrawing: boolean;
  canFinish: boolean;
  start: () => void;
  addVertex: (vertex: LngLat) => void;
  /** Cierra el polígono; `null` si aún no tiene vértices suficientes. */
  finish: () => Polygon | null;
  cancel: () => void;
}

/** Estado del dibujo de un polígono clic a clic. */
export function useDrawing(): Drawing {
  const [vertices, setVertices] = useState<LngLat[]>([]);
  const [isDrawing, setIsDrawing] = useState(false);

  const start = useCallback(() => {
    setVertices([]);
    setIsDrawing(true);
  }, []);

  const addVertex = useCallback((vertex: LngLat) => {
    setVertices((current) => [...current, vertex]);
  }, []);

  const cancel = useCallback(() => {
    setVertices([]);
    setIsDrawing(false);
  }, []);

  const finish = useCallback((): Polygon | null => {
    if (!canClose(vertices)) return null;
    cancel();
    return closePolygon(vertices);
  }, [vertices, cancel]);

  return { vertices, isDrawing, canFinish: canClose(vertices), start, addVertex, finish, cancel };
}
