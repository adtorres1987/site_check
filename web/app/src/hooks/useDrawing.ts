"use client";

import { useCallback, useState } from "react";

import { MIN_VERTICES } from "@/lib/drawing";

/** `finishing`: the user asked to close the polygon; the map closes it and calls `ended`. */
export type DrawState = "off" | "drawing" | "finishing";

export interface Drawing {
  state: DrawState;
  isDrawing: boolean;
  vertexCount: number;
  canFinish: boolean;
  start: () => void;
  finish: () => void;
  cancel: () => void;
  /** The map stopped drawing (polygon closed, Enter, Escape or `finish`). */
  ended: () => void;
  countVertices: (count: number) => void;
}

/** What the side panel asks of the drawing on the map, and what the map reports back. */
export function useDrawing(): Drawing {
  const [state, setState] = useState<DrawState>("off");
  const [vertexCount, setVertexCount] = useState(0);

  const stop = useCallback(() => {
    setState("off");
    setVertexCount(0);
  }, []);

  const start = useCallback(() => {
    setVertexCount(0);
    setState("drawing");
  }, []);

  const finish = useCallback(() => setState("finishing"), []);

  return {
    state,
    isDrawing: state !== "off",
    vertexCount,
    canFinish: vertexCount >= MIN_VERTICES,
    start,
    finish,
    cancel: stop,
    ended: stop,
    countVertices: setVertexCount,
  };
}
