import type * as Leaflet from "leaflet";

// A blocked tile can be a decodable PNG. An <img> "load" event alone cannot
// distinguish it from a real tile. Check HTTP status first and honor HTTP caching.
export function streetTiles(L: typeof Leaflet) {
  const requests = new Map<HTMLElement, AbortController>();
  class Streets extends L.GridLayer {
    protected createTile({ x, y, z }: Leaflet.Coords, done: Leaflet.DoneCallback) {
      const tile = document.createElement("img");
      tile.alt = "";
      const controller = new AbortController();
      requests.set(tile, controller);
      let expired = false;
      const timer = window.setTimeout(() => {
        expired = true;
        controller.abort();
      }, 8500);
      const load = async () => {
        let url: string | undefined;
        try {
          const response = await fetch(`https://tile.openstreetmap.org/${z}/${x}/${y}.png`, {
            // Only the site origin identifies the application. Keep the document's
            // stricter policy on all unrelated requests, including OAuth callbacks.
            referrerPolicy: "strict-origin",
            credentials: "omit",
            redirect: "error",
            signal: controller.signal,
          });
          if (!response.ok || !response.headers.get("content-type")?.startsWith("image/"))
            throw new Error("Map tile unavailable");
          url = URL.createObjectURL(await response.blob());
          tile.src = url;
          await tile.decode();
          if (expired) throw new Error("Map tile timed out");
          if (requests.has(tile)) done(undefined, tile);
        } catch {
          if (requests.has(tile)) done(new Error("Map tile unavailable"), tile);
        } finally {
          window.clearTimeout(timer);
          requests.delete(tile);
          if (url) URL.revokeObjectURL(url);
        }
      };
      void load();
      return tile;
    }
  }
  const tiles = new Streets({
    attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
    maxZoom: 19,
    updateWhenIdle: true,
    keepBuffer: 1,
  });
  function cancel(tile: HTMLElement) {
    const request = requests.get(tile);
    requests.delete(tile);
    request?.abort();
  }
  tiles.on("tileunload", (event: Leaflet.TileEvent) => cancel(event.tile));
  tiles.on("remove", () => requests.forEach((_, tile) => cancel(tile)));
  return tiles;
}
