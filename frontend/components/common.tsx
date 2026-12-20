import { useEffect, useRef, useState } from "react";
import { useReducedMotion, motion, animate } from "framer-motion";
import {
  Archive,
  Truck,
  PackageOpen,
  HeartHandshake,
  TriangleAlert,
  BadgeCheck,
  LockKeyhole,
  Thermometer,
  ChevronRight,
  ShieldCheck,
  ArrowRight,
  PauseCircle,
} from "lucide-react";
import { Button } from "./ui/button";
import type { Board, Load } from "../lib/generated";
import { source, time, disclaimer } from "../lib/api";

export function Count({
  n,
  decimals = 0,
  from = n,
}: {
  n: number;
  decimals?: number;
  from?: number;
}) {
  const prev = useRef(from),
    [x, set] = useState(from),
    less = useReducedMotion();
  useEffect(() => {
    if (less || prev.current === n) {
      set(n);
      prev.current = n;
      return;
    }
    const ctrl = animate(prev.current, n, {
      duration: 0.45,
      ease: "easeOut",
      onUpdate: (v) => {
        prev.current = v;
        set(v);
      },
    });
    return () => ctrl.stop();
  }, [n, less]);
  return (
    <span className="numeric" data-count={n}>
      {(less ? n : x).toFixed(decimals)}
    </span>
  );
}
export function Status({ text, tone = "" }: { text: string; tone?: string }) {
  const Icon = /HOLD|REVIEW|PARTIAL|REGRESSION|FALLBACK|STALE|FAILED/i.test(
    text,
  )
    ? TriangleAlert
    : /LOCKED/i.test(text)
      ? LockKeyhole
      : /pending|held/i.test(text)
        ? PauseCircle
        : /delivered|handoff/i.test(text)
          ? HeartHandshake
          : /transit/i.test(text)
            ? Truck
            : BadgeCheck;
  return (
    <span className={"tag " + tone}>
      <Icon size={14} />
      {text.replaceAll("_", " ")}
    </span>
  );
}
export function Level({ value }: { value: number | null }) {
  if (value === null) return <Status tone="hot" text="HOLD" />;
  const [label, style] =
    value >= 70
      ? ["High", "hot"]
      : value >= 60
        ? ["Elevated", "elevated"]
        : value >= 45
          ? ["Moderate", "moderate"]
          : ["Low", "low"];
  return (
    <span className={"tag " + style}>
      <Thermometer size={15} />
      {value.toFixed(2)} · {label}
    </span>
  );
}
export function Provenance({ b }: { b: Board }) {
  return (
    <p className="small flex items-center gap-2 flex-wrap">
      <ShieldCheck size={15} />
      {source(b)} · {time(b.zones[0]?.fetched_at)}
      {b.zones.some((z) => z.status === "manual")
        ? " · Includes manual scores"
        : ""}
    </p>
  );
}
export const buckets = ["Available", "Reserved", "In transit", "Delivered"];
const icons = [PackageOpen, Archive, Truck, HeartHandshake];
export function Pipeline({ values }: { values: number[] }) {
  const last = useRef(values),
    reduced = useReducedMotion(),
    [flow, change] = useState<{ a: number; b: number; k: string }>();
  const key = values.join("/");
  useEffect(() => {
    const a = last.current.findIndex((v, i) => v > values[i]),
      b = last.current.findIndex((v, i) => v < values[i]);
    last.current = values;
    if (a >= 0 && b >= 0) change({ a, b, k: key });
  }, [key, values]);
  return (
    <div className="pipeline" data-testid="pipeline">
      {values.map((n, i) => {
        const Icon = icons[i];
        return (
          <div
            className={"bucket b" + i}
            key={i}
            style={
              {
                "--digits": Math.max(3, String(n).length),
              } as React.CSSProperties
            }
          >
            <div className="row">
              <span className="orb">
                <Icon size={19} />
              </span>
              {i !== 3 && <ChevronRight size={16} className="chev" />}
            </div>
            <strong>
              <Count n={n} />
            </strong>
            <span>{buckets[i]}</span>
          </div>
        );
      })}
      {flow && !reduced && (
        <motion.div
          key={flow.k}
          aria-hidden
          className="flow"
          style={{ left: 12.5 + 25 * flow.a + "%" }}
          animate={{
            x: [0, (flow.b - flow.a) * 100 + "%"],
            opacity: [0, 1, 1, 0],
          }}
          transition={{ duration: 0.75 }}
        >
          <i />
        </motion.div>
      )}
    </div>
  );
}
const steps = [
  "Start with 50 blankets",
  "Reserve 30 for A",
  "Collect 30",
  "A revises to 20",
  "A accepts 20",
  "Redirect 10 to B",
  "B accepts 10",
];
const rows = [
  [50, 0, 0, 0],
  [20, 30, 0, 0],
  [20, 0, 30, 0],
  [20, 0, 30, 0],
  [20, 0, 10, 20],
  [20, 0, 10, 20],
  [20, 0, 0, 30],
];
export function Walkthrough() {
  const [i, set] = useState(0),
    [back, toggle] = useState(false);
  const text =
    back && i === 5
      ? "Return pending · still in transit"
      : back && i === 6
        ? "Origin confirms receipt of 10"
        : steps[i];
  return (
    <div className="stack">
      <p>
        Worked example · 50 blankets. Shelter A requests 30 and B requests 10.
        This replay is separate from the ledger.
      </p>
      <div className="row">
        <Button
          variant={back ? "outline" : "default"}
          onClick={() => toggle(false)}
        >
          B accepts
        </Button>
        <Button
          variant={back ? "default" : "outline"}
          onClick={() => toggle(true)}
        >
          B declines
        </Button>
      </div>
      <Pipeline values={back && i === 6 ? [30, 0, 0, 20] : rows[i]} />
      <h3 aria-live="polite">
        {i + 1} / 7 · {text}
      </h3>
      <div className="row">
        {steps.map((s, k) => (
          <button
            className={"icon " + (k === i ? "selected" : "")}
            key={s}
            onClick={() => set(k)}
            aria-label={"Step " + (k + 1)}
          >
            {k + 1}
          </button>
        ))}
      </div>
      <div className="row">
        <Button variant="outline" onClick={() => set(i - 1)} disabled={!i}>
          Previous
        </Button>
        <Button onClick={() => set((i + 1) % 7)}>
          {i === 6 ? "Replay" : "Next step"}
          <ArrowRight />
        </Button>
      </div>
    </div>
  );
}
export function ErrorBox({ error }: { error: unknown }) {
  return error ? (
    <div className="notice error" role="alert" aria-live="assertive">
      <TriangleAlert />
      {error instanceof Error ? error.message : String(error)}
    </div>
  ) : null;
}
export function TaskStatus({ t }: { t: Load }) {
  return (
    <Status
      text={t.status}
      tone={
        t.status === "DELIVERED"
          ? "warm"
          : t.status === "NEEDS_REVIEW"
            ? "hot"
            : ""
      }
    />
  );
}
export function ScoreNote() {
  return <p className="note">{disclaimer}</p>;
}
