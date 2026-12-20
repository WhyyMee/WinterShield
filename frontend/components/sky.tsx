import { jumpTo, MotionSwitch } from "./effects";
import { useEffect, useRef, useState } from "react";
import {
  ArrowDown,
  ArrowUpRight,
  Compass,
  MapPin,
  Menu,
  Snowflake,
} from "lucide-react";

import type { Board } from "../lib/generated";
import { summary, live, type Item, names } from "../lib/api";
import { Sheet } from "./ui/sheet";
import { Pipeline } from "./common";

// Deterministic positions keep the server-rendered snow identical through hydration.
const flakes = Array.from({ length: 68 }, (_, i) => ({
  left: ((i * 137.54) % 100) + "%",
  animationDelay: -((i * 2.37) % 20) + "s",
  animationDuration: 11 + ((i * 7) % 13) + "s",
  opacity: 0.32 + ((i * 19) % 60) / 100,
  width: (i % 11 === 0 ? 11 : 1.6 + ((i * 17) % 30) / 10) + "px",
}));
export function Sky({ paused = false }: { paused?: boolean }) {
  const ref = useRef<HTMLDivElement>(null);
  const [idle, rest] = useState(false);
  useEffect(() => {
    let visible = true;
    function update() {
      rest(!visible || document.hidden);
    }
    if (!("IntersectionObserver" in window)) return;
    const io = new IntersectionObserver(([entry]) => {
      visible = entry.isIntersecting;
      update();
    });
    io.observe(ref.current!);
    document.addEventListener("visibilitychange", update);
    update();
    return () => {
      io.disconnect();
      document.removeEventListener("visibilitychange", update);
    };
  }, []);
  return (
    <div className="horizon-scene" aria-hidden ref={ref}>
      <div className="lake-photo" />
      <div
        className="snow"
        style={{ animationPlayState: paused || idle ? "paused" : "running" }}
      >
        {flakes.map((style, i) => (
          <i key={i} style={style}>
            {i % 11 === 0 && <Snowflake />}
          </i>
        ))}
      </div>
    </div>
  );
}
export function Wordmark() {
  return (
    <span className="horizon-mark">
      <Compass />
      <span>
        WinterShield<small>Delhi relief</small>
      </span>
    </span>
  );
}

export function Horizon({
  b,
  item,
  go,
  pages,
  paused,
  toggle,
}: {
  b?: Board;
  item: Item;
  go: (n: number) => void;
  pages: readonly string[];
  paused: boolean;
  toggle: () => void;
}) {
  const [menu, show] = useState(false);
  const info = b && summary(b);
  function jump(i: number) {
    show(false);
    go(i);
  }
  return (
    <section
      id="horizon"
      aria-label="WinterShield overview"
      className="horizon"
    >
      <Sky paused={paused} />
      <div className="horizon-head">
        <a href="#horizon" title="WinterShield home">
          <Wordmark />
        </a>
        <div className="horizon-links">
          {pages.slice(0, 3).map((name, i) => (
            <button
              key={name}
              aria-label={"Open " + name}
              onClick={() => jump(i)}
            >
              {name}
            </button>
          ))}
        </div>
        <div className="horizon-quick">
          <button className="horizon-plan" onClick={() => jump(5)}>
            View demo <ArrowUpRight />
          </button>
          <button
            className="horizon-menu"
            aria-label="Open navigation"
            onClick={() => show(true)}
          >
            <Menu />
          </button>
        </div>
      </div>
      <div className="horizon-type">
        <p className="horizon-kicker">Delhi winter response</p>
        <h1>WinterShield</h1>
        <p className="horizon-sub">
          Blankets and jackets for Delhi’s shelters.
        </p>
      </div>
      <div className="horizon-bottom">
        <div className="horizon-facts">
          <div className="horizon-lead">
            {info ? (
              <>
                <span>{info.buckets[0]} available.</span>{" "}
                <em>{info.outstanding} needed.</em>
              </>
            ) : (
              <>
                <span>Delhi relief.</span> <em>Winter supplies.</em>
              </>
            )}
          </div>
          <div className="horizon-outline">
            {b && (
              <>
                <span>
                  <b>{b.requests.length}</b> shelters
                </span>
                <span>
                  <b>{b.stock.length}</b> collection points
                </span>
              </>
            )}
          </div>
          <div className="horizon-actions">
            <button onClick={() => jump(2)}>
              Plan distribution <ArrowUpRight />
            </button>
            <button
              onClick={() =>
                document.getElementById("inventory")
                  ? jumpTo("inventory", paused)
                  : jump(0)
              }
            >
              View inventory <ArrowDown />
            </button>
          </div>
        </div>
        <div className="horizon-meta">
          <span>
            <MapPin /> Delhi, India <i /> {live ? "Live" : "Mock data"} <i />{" "}
            {item}s
          </span>
          <div>
            <MotionSwitch still={paused} toggle={toggle} />
            <button onClick={() => jump(0)}>
              Scroll to explore <ArrowDown />
            </button>
          </div>
        </div>
      </div>
      {menu && (
        <Sheet title="Navigation" close={() => show(false)}>
          <div className="mobile-links">
            {pages.map((p, i) => (
              <button key={p} onClick={() => jump(i)}>
                {p} <ArrowUpRight />
              </button>
            ))}
          </div>
        </Sheet>
      )}
    </section>
  );
}

export function CollectionGallery({ b, item }: { b: Board; item: Item }) {
  const [site, pick] = useState<string | null>(null);
  const selected = b.stock.find((x) => x.origin_id === site);
  return (
    <section aria-label="Explore collection points" className="places">
      {b.stock.map((x, i) => (
        <button
          key={x.origin_id}
          onClick={() => pick(x.origin_id)}
          className="place"
          title={"View " + names(item, x.origin_id) + " stock"}
        >
          <span className={"place-image location-" + x.origin_id} />
          <span className="place-tag">
            {x.origin_id} /{" "}
            {names(item, x.origin_id).replace(" collection point", "")}
          </span>
          <span className="place-count">
            {x.available} available <ArrowUpRight />
          </span>
        </button>
      ))}
      {selected && (
        <Sheet title={names(item, selected.origin_id)} close={() => pick(null)}>
          <div className="stack">
            <div
              className={"place-photo location-" + selected.origin_id}
              aria-hidden
            />
            <p className="dispatch-caption">
              {selected.origin_id} / {item}s
            </p>
            <Pipeline
              values={[
                selected.available,
                selected.reserved,
                selected.in_transit,
                selected.delivered,
              ]}
            />
            <p>
              Net donations · {selected.net_donations} {item}s
            </p>
          </div>
        </Sheet>
      )}
    </section>
  );
}
