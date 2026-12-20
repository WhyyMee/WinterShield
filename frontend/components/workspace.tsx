import { useEffects, ScrollTools, Shortcuts, MotionSwitch } from "./effects";
import { useState, useEffect, useMemo } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import {
  Bell,
  ArrowUp,
  LayoutDashboard,
  Map,
  Route,
  Shuffle,
  ShieldAlert,
  PlayCircle,
  Moon,
  Sun,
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
  cloudActor,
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
import { Sky, Horizon, Wordmark, CollectionGallery } from "./sky";
import { Dashboard, Held } from "./dashboard";
import { Atlas } from "./atlas";
import { Optimizer } from "./optimizer";
import { Volunteer } from "./volunteer";
import { Replan } from "./replan";
import { Notifications, useInbox } from "./notifications";
import { CloudLedger } from "./cloud-ledger";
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
  "Notifications",
];
const glyphs = [
  LayoutDashboard,
  Map,
  Route,
  Shuffle,
  ShieldAlert,
  PlayCircle,
  Bell,
];
export type Work = {
  cloud: boolean;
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
  const [cloud, onCloud] = useState(false);
  const [ready, start] = useState(false);
  useEffect(() => {
    const actor = cloudActor();
    if (actor) {
      role(actor);
      onCloud(true);
    }
    start(true);
  }, []);
  const [page, setPage] = useState(0),
    { still: paused, toggle } = useEffects(),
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
    less = useReducedMotion() || paused;
  useEffect(() => {
    try {
      theme(localStorage.getItem("theme") === "light");
    } catch {
      /* Ephemeral browser */
    }
  }, []);
  useEffect(() => {
    document.documentElement.dataset.theme = light ? "light" : "dark";
  }, [light]);
  function go(next: number) {
    if (cloudActor() && next === 5) {
      window.location.assign("/demo");
      return;
    }
    setPage(next);
    requestAnimationFrame(() => {
      const el = document.getElementById("dispatch");
      if (!el) return;
      el.scrollIntoView({
        behavior: next === page && !less ? "smooth" : "instant",
        block: "start",
      });
      el.focus({ preventScroll: true });
    });
  }
  const a = useMemo(() => api(s, who), [s, who]),
    co = who === "dispatcher";
  const navPages = cloud && co ? [...pages, "Notifications"] : pages;
  const inbox = useInbox(cloud && co, page === 6);
  const myTeam = inbox.data?.teams.find(
    (t) => t.username === inbox.data.viewer,
  );
  const count = inbox.data?.pending.length;
  const read = useQuery({
    enabled: ready,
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
          cloud,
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
      <ScrollTools still={paused} />
      <a href="#main" className="skip">
        Skip to content
      </a>
      {co && page === 0 && (
        <Horizon
          b={b ?? undefined}
          item={s.item}
          pages={navPages}
          go={go}
          paused={paused}
          toggle={toggle}
        />
      )}
      <header id="dispatch" tabIndex={-1}>
        <div className="shell top">
          <button
            className="back-home"
            title="WinterShield home"
            onClick={() => {
              if (!co && !cloud) role("dispatcher");
              setPage(0);
              window.scrollTo({
                top: 0,
                behavior: less ? "instant" : "smooth",
              });
            }}
          >
            <Wordmark />
          </button>
          <span
            className={"tag mode " + (live ? "good" : "")}
            data-testid="mode"
          >
            {live ? <Radio /> : <Database />}
            {live ? "LIVE" : "MOCK DATA"}
          </span>
          <div className="row controls">
            <MotionSwitch still={paused} toggle={toggle} />
            <button
              className="icon"
              aria-label={light ? "Dark theme" : "Light theme"}
              onClick={() => {
                try {
                  localStorage.setItem("theme", light ? "dark" : "light");
                } catch {
                  /* Keep the tab-local preference */
                }
                theme(!light);
              }}
            >
              {light ? <Moon /> : <Sun />}
            </button>
            {cloud ? (
              <form
                className="cloud-identity"
                method="post"
                action="/auth/logout"
              >
                <span
                  title={
                    document.querySelector<HTMLMetaElement>(
                      'meta[name="ws-user"]',
                    )?.content
                  }
                >
                  {co
                    ? myTeam
                      ? myTeam.area +
                        " · " +
                        (myTeam.available ? "On duty" : "Off duty")
                      : "Coordinator"
                    : who}
                </span>
                <button type="submit" className="link">
                  Sign out
                </button>
              </form>
            ) : (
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
            )}
          </div>
        </div>
        {co && (
          <nav className="shell row" aria-label="Coordinator">
            {navPages.map((p, i) => {
              const I = glyphs[i];
              return (
                <button
                  key={p}
                  className={
                    "nav " + (i === 5 ? "demoLink" : i === 6 ? "ngo-tab" : "")
                  }
                  aria-current={page === i ? "page" : undefined}
                  onClick={() => go(i)}
                >
                  <I />
                  {cloud && i === 5 ? "Isolated demo" : p}
                  {i === 6 && (
                    <strong
                      aria-live="polite"
                      className="inbox-count"
                      aria-label={
                        inbox.isError
                          ? "Inbox unavailable"
                          : count == null
                            ? "Checking requests"
                            : count + " pending"
                      }
                    >
                      {inbox.isError ? "!" : (count ?? "…")}
                    </strong>
                  )}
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
          <div
            key={"head" + page}
            className={
              page === 0 ? "dispatch-title" : "dispatch-title panorama"
            }
          >
            {page !== 0 && <Sky paused={paused} />}
            <div>
              <div className="dispatch-caption">
                {String(page + 1).padStart(2, "0")} / {navPages[page]}
              </div>
              {page === 0 ? (
                <h2>
                  Relief overview.
                  <br />
                  <span>
                    {s.item === "blanket" ? "Blankets" : "Jackets"} across
                    Delhi.
                  </span>
                </h2>
              ) : (
                <h1>{titles[page]}</h1>
              )}
            </div>
            <p>
              {page === 6
                ? "NGO requests · Blankets and jackets"
                : b
                  ? source(b)
                  : "Delhi relief network"}
            </p>
          </div>
        )}
        {page !== 6 && (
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
        )}
        {co && cloud && page === 0 && myTeam && !myTeam.available && (
          <div className="notice shift-nudge">
            <Bell /> {myTeam.area} · Off duty
            {inbox.data?.queued ? " · " + inbox.data.queued + " waiting" : ""}
            <button className="link" onClick={() => go(6)}>
              Open Notifications to start a shift
            </button>
          </div>
        )}
        {co && page === 0 && b && (
          <>
            <div className="quick-access">
              <Shortcuts still={paused} />
              {cloud && (
                <CloudLedger
                  api={a}
                  item={s.item}
                  version={b.snapshot_version}
                />
              )}
            </div>
            <CollectionGallery b={b} item={s.item} />
          </>
        )}
        {page !== 6 && read.isPending && (
          <div className="skeleton" role="status">
            Loading {s.item} records…
          </div>
        )}
        {page !== 6 && <ErrorBox error={read.error} />}
        {page !== 6 &&
          b &&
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
            {co && cloud && page === 6 ? (
              <Notifications clearPlan={() => setReport(null)} inbox={inbox} />
            ) : co ? (
              w &&
              [
                <Dashboard key="d" w={w} />,
                <Atlas key="m" w={w} />,
                <Optimizer key="o" w={w} />,
                <Replan key="r" w={w} />,
                <Held key="h" w={w} />,
                <Demo key="e" w={w} />,
              ][page]
            ) : (
              t && <Volunteer {...{ a, s, t, who, refresh }} />
            )}
          </motion.div>
        </AnimatePresence>
      </main>
      <footer className="shell horizon-foot">
        <Wordmark />
        <p>{disclaimer}</p>
        <button
          onClick={() =>
            window.scrollTo({ top: 0, behavior: less ? "instant" : "smooth" })
          }
        >
          Back to top <ArrowUp />
        </button>
      </footer>
      {walk && (
        <Sheet title="Walkthrough" close={() => show(false)}>
          <Walkthrough />
        </Sheet>
      )}
    </>
  );
}
