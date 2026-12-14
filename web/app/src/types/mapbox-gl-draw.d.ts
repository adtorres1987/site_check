/**
 * The part of Mapbox GL Draw's API the app uses.
 *
 * Written here instead of installing `@types/mapbox__mapbox-gl-draw`, which pulls in the whole `mapbox-gl`
 * package (another map library, under Mapbox's terms) only for its types.
 */
declare module "@mapbox/mapbox-gl-draw" {
  import type { FeatureCollection } from "geojson";

  export interface DrawOptions {
    displayControlsDefault?: boolean;
    boxSelect?: boolean;
    keybindings?: boolean;
    touchEnabled?: boolean;
    styles?: readonly object[];
  }

  export default class MapboxDraw {
    constructor(options?: DrawOptions);
    /** Shared constants; `classes` holds the CSS class names Draw looks for on the map. */
    static constants: { classes: Record<string, string> };
    onAdd(map: unknown): HTMLElement;
    onRemove(map: unknown): void;
    changeMode(mode: string): this;
    getMode(): string;
    getAll(): FeatureCollection;
    deleteAll(): this;
  }
}
