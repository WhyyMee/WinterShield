import { useState, useEffect, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Shield,
  Snowflake,
  LayoutDashboard,
  Map,
  Route,
  Shuffle,
  ShieldAlert,
  PlayCircle,
  Moon,
  Sun,
  MapPin,
  UserRound,
  Layers,
  Shirt,
  Radio,
  Database,
  PanelTopOpen,
  RefreshCw,
} from "lucide-react";
import {
  api,
  people,
  live,
  disclaimer,
  source,
  type Session,
  type API,
  type Role,
  type Plan,
} from "../lib/api";
import type { Board, Load } from "../lib/generated";
import { Button } from "./ui/button";
import { Sheet } from "./ui/sheet";
import { ErrorBox, Walkthrough } from "./common";
import { Sky } from "./sky";
import { Dashboard, Held } from "./dashboard";
import { Atlas } from "./atlas";
import { Optimizer } from "./optimizer";
import { Volunteer } from "./volunteer";
import { Replan } from "./replan";
import { Demo } from "./demo";
const pages = [
  "Dashboard",
  "Map",
  "Optimizer",
  "Replanning",
  "Held zones",
  "Demo",
] as const;
const titles = [
  "Relief overview",
  "Shelter map",
  "Distribution plan",
  "Replanning",
  "Priority review",
  "Demo console",
];
const glyphs = [LayoutDashboard, Map, Route, Shuffle, ShieldAlert, PlayCircle];
export type Work = {
  s: Session;
  a: API;
  b: Board;
  tasks: Load[];
  refresh: () => Promise<void>;
  go: (n: number) => void;
  reset: (weather?: boolean) => Session;
  report: Plan | null;
  setReport: (v: Plan | null) => void;
  walk: () => void;
};
export function Workspace() {
  const [page, go] = useState(0),
    [who, role] = useState<Role>("dispatcher"),
    [light, theme] = useState(false),
    [walk, show] = useState(false);
  const [s, set] = useState<Session>({
    item: "blanket",
    run: "initial",
    weather: false,
  });
  const [report, setReport] = useState<Plan | null>(null),
    client = useQueryClient(),
    less = useReducedMotion();
  useEffect(() => {
    theme(localStorage.getItem("theme") === "light");
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = light ? "light" : "dark";
  }, [light]);
  const a = useMemo(() => api(s, who), [s, who]),
    co = who === "dispatcher";
  const read = useQuery({
    queryKey: ["run", s, who],
    queryFn: async () => {
      const [b, t] = await Promise.all([
        co ? a("/v1/board") : null,
        a("/v1/tasks"),
      ]);
      return { b, t };
    },
    placeholderData: (old) =>
      page === 5 && co && old?.b?.stock[0]?.item === s.item ? old : undefined,
    refetchInterval: live ? 30000 : false,
  });
  const refresh = () => client.invalidateQueries({ queryKey: ["run"] });
  function reset(weather = false) {
    const next = { ...s, run: crypto.randomUUID(), weather };
    setReport(null);
    set(next);
    return next;
  }
  const b = read.data?.b,
    t = read.data?.t;
  const w =
    b && t
      ? {
          s,
          a,
          b,
          tasks: t.tasks,
          refresh,
          go,
          reset,
          report,
          setReport,
          walk: () => show(true),
        }
      : null;
  const held = b?.zones.filter((z) => z.status === "held").length;
  return (
    <>
      <a href="#main" className="skip">
        Skip to content
      </a>
      <header>
        <div className="shell top">
          <div className="row brand">
            <span className="logo">
              <Shield />
              <Snowflake />
            </span>
            WinterShield
          </div>
          <span
            className={"tag mode " + (live ? "good" : "")}
            data-testid="mode"
          >
            {live ? <Radio /> : <Database />}
            {live ? "LIVE" : "MOCK DATA"}
          </span>
          <div className="row controls">
            <button
              className="icon"
              aria-label={light ? "Dark theme" : "Light theme"}
              onClick={() => {
                localStorage.setItem("theme", light ? "dark" : "light");
                theme(!light);
              }}
            >
              {light ? <Moon /> : <Sun />}
            </button>
            <label className="actor">
              <UserRound />
              <select
                aria-label="Acting as"
                value={who}
                onChange={(e) => {
                  role(e.target.value as Role);
                  go(0);
                }}
              >
                {(Object.keys(people) as Role[]).map((k) => (
                  <option key={k} value={k}>
                    {people[k]}
                  </option>
                ))}
              </select>
            </label>
          </div>
        </div>
        {co && (
          <nav className="shell row" aria-label="Coordinator">
            {pages.map((p, i) => {
              const I = glyphs[i];
              return (
                <button
                  key={p}
                  className={"nav " + (i === 5 ? "demoLink" : "")}
                  aria-current={page === i ? "page" : undefined}
                  onClick={() => go(i)}
                >
                  <I />
                  {p}
                  {i === 4 && held ? " (" + held + ")" : null}
                  {page === i && (
                    <motion.span
                      layoutId="underline"
                      transition={{ duration: less ? 0 : 0.21 }}
                    />
                  )}
                </button>
              );
            })}
          </nav>
        )}
      </header>
      <main className="shell" id="main">
        {co && (
          <div className="hero">
            <Sky />
            <div className="relative">
              <div className="kicker row">
                <MapPin />
                Delhi · Winter response
              </div>
              <h1>{titles[page]}</h1>
              <p>{b ? source(b) : "Delhi relief network"}</p>
            </div>
          </div>
        )}
        <div className="spread row toolbar">
          <div className="switch" role="group" aria-label="Supply item">
            {(["blanket", "jacket"] as const).map((k, i) => (
              <button
                key={k}
                aria-pressed={s.item === k}
                onClick={() => {
                  if (k !== s.item) {
                    setReport(null);
                    set({ ...s, item: k });
                  }
                }}
              >
                {i ? <Shirt /> : <Layers />}
                {i ? "Jackets" : "Blankets"}
              </button>
            ))}
          </div>
          <div className="row">
            {co && (
              <Button variant="ghost" onClick={() => show(true)}>
                <PanelTopOpen />
                Walkthrough
              </Button>
            )}
            <button
              aria-label="Refresh data"
              className="icon"
              onClick={() => refresh()}
            >
              <RefreshCw />
            </button>
          </div>
        </div>
        {read.isPending && (
          <div className="skeleton" role="status">
            Loading {s.item} records…
          </div>
        )}
        <ErrorBox error={read.error} />
        {b &&
          b.zones.some((z) =>
            z.issues.some((x) => x.includes("Open-Meteo")),
          ) && (
            <div className="notice error" role="status">
              <ShieldAlert />
              Open-Meteo on HOLD. Weather readings for affected zones use
              SIMULATED REPLAY, 18 Dec 2026.{" "}
              <button className="link" onClick={() => go(4)}>
                Review held zones
              </button>
            </div>
          )}
        <AnimatePresence mode="wait" initial={false}>
          <motion.div
            key={who + page + s.item}
            initial={{ opacity: 0, y: less ? 0 : 7 }}
            animate={{ opacity: 1, y: 0 }}
            exit={{ opacity: 0 }}
            transition={{ duration: less ? 0 : 0.16 }}
          >
            {co
              ? w &&
                [
                  <Dashboard key="d" w={w} />,
                  <Atlas key="m" w={w} />,
                  <Optimizer key="o" w={w} />,
                  <Replan key="r" w={w} />,
                  <Held key="h" w={w} />,
                  <Demo key="e" w={w} />,
                ][page]
              : t && <Volunteer {...{ a, s, t, who, refresh }} />}
          </motion.div>
        </AnimatePresence>
      </main>
      <footer className="shell">{disclaimer}</footer>
      {walk && (
        <Sheet title="Walkthrough" close={() => show(false)}>
          <Walkthrough />
        </Sheet>
      )}
    </>
  );
}
