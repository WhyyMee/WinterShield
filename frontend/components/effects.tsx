"use client";
import { useEffect, useState, useRef } from "react";
import { ArrowDownRight, ArrowUp, Pause, Play } from "lucide-react";

const key = "ws-motion-paused";
export function useEffects() {
  const [paused, setPaused] = useState(false),
    [reduce, setReduce] = useState(false);
  useEffect(() => {
    const media = window.matchMedia("(prefers-reduced-motion: reduce)");
    const update = () => setReduce(media.matches);
    update();
    try {
      setPaused(localStorage.getItem(key) === "yes");
    } catch {}
    media.addEventListener("change", update);
    return () => media.removeEventListener("change", update);
  }, []);
  const still = paused || reduce;
  useEffect(() => {
    const root = document.documentElement;
    root.toggleAttribute("data-still", still);
    return () => {
      root.removeAttribute("data-still");
    };
  }, [still]);
  function toggle() {
    try {
      localStorage.setItem(key, paused ? "no" : "yes");
    } catch {}
    setPaused(!paused);
  }
  return { still, toggle };
}
export function MotionSwitch({
  still,
  toggle,
}: {
  still: boolean;
  toggle: () => void;
}) {
  const label = still ? "Resume effects" : "Pause effects";
  return (
    <button
      type="button"
      className="motion-switch"
      onClick={toggle}
      aria-label={label}
      title={label}
    >
      {still ? <Play aria-hidden /> : <Pause aria-hidden />}
    </button>
  );
}
export function jumpTo(id: string, still: boolean) {
  const el = document.getElementById(id);
  el?.focus({ preventScroll: true });
  el?.scrollIntoView({
    behavior: still ? "instant" : "smooth",
    block: "start",
  });
}
export function Shortcuts({ still }: { still: boolean }) {
  return (
    <div className="jump-row" role="group" aria-label="Dashboard sections">
      <span>Jump to</span>
      {["Inventory", "Demand", "Priorities"].map((name) => (
        <button key={name} onClick={() => jumpTo(name.toLowerCase(), still)}>
          {name}
          <ArrowDownRight aria-hidden />
        </button>
      ))}
    </div>
  );
}

// Read the visible scenes together, then batch all transforms in one frame.
// No scroll interception, idle animation loop or re-render per frame.
export function ScrollTools({
  still,
  target = "dispatch",
}: {
  still: boolean;
  target?: string;
}) {
  const bar = useRef<HTMLDivElement>(null);
  const [away, setAway] = useState(false);
  useEffect(() => {
    const scenes = new Set<HTMLElement>();
    const observed = new Set<HTMLElement>();
    let frame = 0;
    function draw() {
      frame = 0;
      if (document.hidden) return;
      const h = innerHeight,
        length = document.documentElement.scrollHeight - h;
      const top = document.getElementById(target)?.getBoundingClientRect().top;
      const end = document
        .querySelector("footer.horizon-foot")
        ?.getBoundingClientRect().top;
      const frames = Array.from(scenes, (el) => {
        const { top, height } = el.getBoundingClientRect();
        const travel =
          el.matches(".horizon-scene") && !el.closest(".intake-cover")
            ? Math.max(0, -top) / Math.max(1, height)
            : (h - height - 2 * top) / (h + height);
        return [el, Math.max(-1, Math.min(1, travel)).toFixed(4)] as const;
      });
      const fraction =
        length > 0 ? Math.min(1, Math.max(0, scrollY / length)) : 0;
      if (bar.current) bar.current.style.transform = "scaleX(" + fraction + ")";
      setAway(
        target !== "request-top" &&
          top !== undefined &&
          top < -Math.max(260, h * 0.52) &&
          (end === undefined || end > h - 80),
      );
      for (const [el, x] of frames) el.style.setProperty("--travel", x);
    }
    function schedule() {
      if (!frame && !document.hidden) frame = requestAnimationFrame(draw);
    }
    const depth = ".horizon-scene,.places,.guide-visual";
    const selector = depth + ",#main .panel,#main .place,.arrival";
    const io =
      still || !("IntersectionObserver" in window)
        ? null
        : new IntersectionObserver(
            (entries) => {
              for (const entry of entries) {
                const el = entry.target as HTMLElement;
                if (el.matches(depth)) {
                  if (entry.isIntersecting) scenes.add(el);
                  else scenes.delete(el);
                } else if (entry.isIntersecting) {
                  el.classList.add("in-view");
                  io?.unobserve(el);
                  observed.delete(el);
                }
              }
              schedule();
            },
            { rootMargin: "0px 0px 14px" },
          );
    function watch(el: HTMLElement) {
      if (!io || observed.has(el) || el.classList.contains("in-view")) return;
      if (!el.matches(depth) && el.getBoundingClientRect().top < innerHeight)
        return;
      observed.add(el);
      io.observe(el);
    }
    const changes = new MutationObserver((records) => {
      for (const r of records)
        for (const el of Array.from(r.addedNodes)) {
          if (!(el instanceof HTMLElement)) continue;
          if (el.matches(selector)) watch(el);
          el.querySelectorAll<HTMLElement>(selector).forEach(watch);
        }
      for (const el of observed)
        if (!el.isConnected) {
          scenes.delete(el);
          observed.delete(el);
          io?.unobserve(el);
        }
    });
    if (io) {
      document.querySelectorAll<HTMLElement>(selector).forEach(watch);
      changes.observe(document.body, { subtree: true, childList: true });
    }
    const resize = new ResizeObserver(schedule);
    resize.observe(document.body);
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    document.addEventListener("visibilitychange", schedule);
    schedule();
    return () => {
      cancelAnimationFrame(frame);
      io?.disconnect();
      resize.disconnect();
      changes.disconnect();
      observed.forEach((el) => el.style.removeProperty("--travel"));
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
      document.removeEventListener("visibilitychange", schedule);
    };
  }, [target, still]);
  const label =
    target === "dispatch" ? "Back to controls" : "Return to sign in";
  return (
    <>
      <div aria-hidden className="scroll-meter" ref={bar} />
      {away && (
        <button
          className="return-key"
          type="button"
          aria-label={label}
          title={label}
          onClick={() => jumpTo(target, still)}
        >
          <ArrowUp />
        </button>
      )}
    </>
  );
}
