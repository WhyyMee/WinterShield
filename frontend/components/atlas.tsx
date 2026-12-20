import { useEffect, useRef, useState } from "react";
import { Button } from "./ui/button";
import { streetTiles } from "../lib/map-tiles";
import type * as L from "leaflet";
import { useQuery } from "@tanstack/react-query";
import { useReducedMotion } from "framer-motion";
import { MapPin, Navigation, CloudOff } from "lucide-react";
import type { Work } from "./workspace";
import { fixtures, names, plan } from "../lib/api";
import { Level, Provenance, Status, ErrorBox } from "./common";
import { Sheet } from "./ui/sheet";
export function Atlas({ w }: { w: Work }) {
  const { s, b, a } = w,
    d = fixtures[s.item].scenario,
    ref = useRef<HTMLDivElement>(null),
    map = useRef<L.Map | null>(null),
    [failed, fail] = useState(false),
    [diagram, showDiagram] = useState(false),
    [drawing, draw] = useState<{ lib: typeof L; view: L.Map } | null>(null),
    [selected, pick] = useState(""),
    less = useReducedMotion();
  const routes = useQuery({
    queryKey: ["map", s, b.snapshot_version],
    queryFn: async () => plan(await a("/v1/plans/compare", { item: s.item })),
  });
  function choose(id: string) {
    const h = d.shelters.find((x) => x.shelter_id === id)!;
    map.current?.flyTo([h.lat, h.lon], 13, { animate: !less, duration: 0.55 });
    pick(id);
  }
  useEffect(() => {
    let cancelled = false,
      observer: ResizeObserver | undefined;
    if (failed && !diagram) return;
    import("leaflet")
      .then((L) => {
        if (!ref.current || cancelled) return;
        const m = (map.current = L.map(ref.current, {
          scrollWheelZoom: false,
          maxZoom: 19,
          fadeAnimation: !less,
          zoomAnimation: !less,
          attributionControl: true,
        }));
        m.fitBounds(
          [...d.shelters, ...d.collection_points].map((h) => [h.lat, h.lon] as L.LatLngTuple),
          { padding: [38, 38] },
        );
        if (!diagram) {
          if (!["https:", "http:"].includes(location.protocol)) {
            fail(true);
            return;
          }
          const tiles = streetTiles(L);
          tiles.once("tileerror", () => {
            if (!cancelled) fail(true);
          });
          tiles.addTo(m);
        }
        draw({ lib: L, view: m });
        observer = new ResizeObserver(() => m.invalidateSize());
        observer.observe(ref.current);
        d.shelters.forEach((h, i) => {
          const z = b.zones.find((v) => v.zone_id === h.zone_id)!,
            p = z.priority;
          const color =
            p === null
              ? "hold"
              : p >= 70
                ? "hot pulse"
                : p >= 60
                  ? "elevated"
                  : p >= 45
                    ? "moderate"
                    : "low";
          const marker = L.marker([h.lat, h.lon], {
            title: h.name,
            keyboard: true,
            icon: L.divIcon({
              className: "mapPin",
              iconSize: [40, 40],
              html:
                '<span class="' +
                color +
                '" style="animation-delay:' +
                i * 0.06 +
                's">' +
                h.shelter_id +
                "</span>",
            }),
          }).addTo(m);
          marker.on("click", () => choose(h.shelter_id));
          marker.getElement()?.addEventListener("keydown", (event) => {
            if (event.key === "Enter" || event.key === " ") {
              event.preventDefault();
              event.stopPropagation();
              choose(h.shelter_id);
            }
          });
          marker
            .getElement()
            ?.setAttribute(
              "aria-label",
              h.shelter_id + " · " + h.name + " · " + (p?.toFixed(2) ?? z.status),
            );
        });
        for (const o of d.collection_points)
          L.marker([o.lat, o.lon], {
            keyboard: false,
            interactive: false,
            title: o.name,
            icon: L.divIcon({
              className: "depot",
              iconSize: [32, 32],
              html: "<b>" + o.origin_id + "</b>",
            }),
          }).addTo(m);
      })
      .catch(() => {
        if (!cancelled) {
          fail(true);
          showDiagram(false);
        }
      });
    return () => {
      cancelled = true;
      draw(null);
      observer?.disconnect();
      map.current?.remove();
      map.current = null;
    };
  }, [failed, diagram, b.zones, s.item, less]);
  // Receiving a plan must not tear down the map and request its tiles again.
  useEffect(() => {
    if (!drawing || drawing.view !== map.current) return;
    const lines = drawing.lib.layerGroup().addTo(drawing.view);
    const seen = new Set<string>();
    for (const t of routes.data?.optimized.trips || []) {
      const o = d.collection_points.find(
          (x) => x.origin_id === t.origin_id,
        )!,
        h = d.shelters.find((x) => x.shelter_id === t.shelter_id)!;
      if (seen.has(t.origin_id + t.shelter_id)) continue;
      seen.add(t.origin_id + t.shelter_id);
      drawing.lib.polyline(
        [
          [o.lat, o.lon],
          [h.lat, h.lon],
        ],
        {
          interactive: false,
          color: "#ba4e23",
          weight: 3,
          dashArray: "7 7",
          className: "route",
        },
      ).addTo(lines);
    }
    return () => { lines.remove(); };
  }, [drawing, routes.data, d]);
  function card(id: string, full = false) {
    const h = d.shelters.find((x) => x.shelter_id === id)!,
      z = b.zones.find((v) => v.zone_id === h.zone_id)!,
      r = b.requests.find((x) => x.shelter_id === id)!;
    return (
      <>
        <span className="row spread">
          <b>
            {id} · {h.name}
          </b>
          {z.status === "no_need" ? (
            <Status text="No need" />
          ) : (
            <Level value={z.priority} />
          )}
        </span>
        <span>
          {r.outstanding} outstanding · {r.committed} committed ·{" "}
          {z.min_c_12h ?? "—"} °C · {z.max_wind_kmh_12h ?? "—"} km/h
        </span>
        <span className="small">
          {b.routes
            .filter((x) => x.shelter_id === id)
            .map(
              (l) =>
                l.origin_id +
                " " +
                (l.reachable
                  ? (l.straight_line_m / 1000).toFixed(2) + " km"
                  : "no route"),
            )
            .join(" · ")}
        </span>
        {full && (
          <>
            <Provenance b={b} />
            <p>
              {z.zone_id} · {z.status} · {z.issues.join(" ")}
            </p>
            <p className="warm">{r.delivered} confirmed deliveries</p>
            {routes.data?.optimized.trips
              .filter((t) => t.shelter_id === id)
              .map((t, i) => (
                <p key={i}>
                  Proposed · {t.quantity} from {names(s.item, t.origin_id)}
                </p>
              ))}
          </>
        )}
      </>
    );
  }
  return (
    <section className="panel stack">
      <Provenance b={b} />
      <div className="row">
        <MapPin />
        {d.shelters.length} shelters ·{" "}
        {d.collection_points
          .map((o) => o.origin_id + " " + o.name.split(" ")[0])
          .join(" · ")}
      </div>
      <p className="row">
        <Navigation />
        Proposed routes · straight-line, not road routes
      </p>
      <ErrorBox error={routes.error} />
      {failed && (
        <>
          <div role="status" className="notice">
            <CloudOff />
            Map tiles unavailable. Shelter list is active.
          </div>
          <div className="row">
            <Button variant="outline" aria-expanded={diagram}
              onClick={() => showDiagram(!diagram)}>
              <Navigation />{diagram ? "Hide route diagram" : "Show route diagram"}
            </Button>
            <Button variant="ghost" onClick={() => { showDiagram(false); fail(false); }}>
              Retry map
            </Button>
          </div>
          {diagram && <p>Relative locations only · No street map · North is up</p>}
        </>
      )}
      {(!failed || diagram) && (
        <div
          className={diagram ? "map diagram" : "map"}
          role="region"
          aria-label={diagram ? "Delhi route diagram" : "Delhi shelter map"}
          ref={ref}
        />
      )}
      <h2>Shelter list</h2>
      <div className="grid gap-3 md:grid-cols-2">
        {d.shelters.map((h) => (
          <button
            key={h.shelter_id}
            className="inset stack text-left"
            onClick={() => choose(h.shelter_id)}
          >
            {card(h.shelter_id)}
          </button>
        ))}
      </div>
      {selected && (
        <Sheet title="Shelter details" close={() => pick("")}>
          <div className="stack">{card(selected, true)}</div>
        </Sheet>
      )}
    </section>
  );
}
