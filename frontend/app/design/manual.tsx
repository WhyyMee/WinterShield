"use client";
import React, {
  createContext,
  useContext,
  useEffect,
  useState,
  useRef,
} from "react";
import {
  motion,
  MotionConfig,
  animate,
  useSpring,
  AnimatePresence,
} from "framer-motion";
import {
  ArrowRight,
  ArrowLeft,
  ArrowUpRight,
  ArrowDownRight,
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Sun,
  Moon,
  SlidersHorizontal,
  RotateCcw,
  MapPin,
  CircleCheck,
  Clock,
  TriangleAlert,
  Lock,
  Check,
  Equal,
  Pause,
  Play,
  X,
  Thermometer,
  Package,
  BookOpen,
  Truck,
  Ticket,
  Minus,
  Ban,
  RotateCw,
  AlertOctagon,
  HandHeart,
  ArrowUp,
  Route,
} from "lucide-react";
import { Bundle, Glyph, Item, Skyline } from "./graphics";
import { durations as dur, out, both, spring } from "./motion";
import capture from "./capture.json";
import frozen from "../../../results/phase3/blanket/planning/snapshot.json";
import compare from "../../../results/phase3/blanket/planning/comparison.json";
import plan from "../../../results/phase3/blanket/planning/optimized.json";
const contents = [
  "Bundle pipeline",
  "Zone priority",
  "Manifest ticket",
  "Ledger tape",
  "Allocation chart",
  "Route markers",
  "Claim race",
  "Solver stages",
  "Foundations",
];
const states = [
  "Default",
  "Hover",
  "Focus",
  "Disabled",
  "Loading",
  "Error",
  "Reduced motion",
];
const labels = ["Available", "Reserved", "In transit", "Delivered"];
const aid =
  "Planning aid only. Not validated for medical or emergency use. All shelters, volunteers and demand are simulated.";
const source = "Simulated replay · 18 Dec 2026 · 17:30 IST";
const { shelters, zones, collection_points: origins } = frozen.scenario;
const ctx = createContext({ mode: "Default", reduce: false, off: false });
const num = (n: number) => String(n).padStart(2, "0");
type Children = { children: React.ReactNode };
function Action({
  children,
  onClick,
  disabled = false,
  name,
  outline = false,
}: {
  onClick: () => void;
  disabled?: boolean;
  name?: string;
  outline?: boolean;
} & Children) {
  const { reduce, off } = useContext(ctx),
    x = useSpring(0, spring),
    y = useSpring(0, spring);
  return (
    <motion.button
      type="button"
      aria-label={name}
      className={"fb-btn " + (outline ? "outline-btn" : "primary-btn")}
      disabled={off || disabled}
      style={{ x, y }}
      onPointerMove={(e) => {
        if (!reduce && e.pointerType === "mouse") {
          const r = e.currentTarget.getBoundingClientRect();
          x.set((e.clientX - r.left - r.width / 2) * 0.045);
          y.set((e.clientY - r.top - r.height / 2) * 0.1);
        }
      }}
      onPointerLeave={() => {
        x.set(0);
        y.set(0);
      }}
      onClick={onClick}
    >
      {children}
    </motion.button>
  );
}
function Count({ n }: { n: number }) {
  const { reduce } = useContext(ctx),
    ref = useRef<HTMLSpanElement>(null),
    last = useRef(0);
  useEffect(() => {
    const el = ref.current!;
    if (reduce) {
      last.current = n;
      el.textContent = String(n);
      return;
    }
    const anim = animate(last.current, n, {
      duration: dur.shift,
      ease: out,
      onUpdate: (v) => {
        last.current = Math.round(v);
        el.textContent = String(last.current);
      },
    });
    return () => anim.stop();
  }, [n, reduce]);
  return <span ref={ref}>{n}</span>;
}
function Stamp({ text }: { text: string }) {
  const Icon =
    (
      {
        Delivered: CircleCheck,
        Claimed: Check,
        "In transit": Truck,
        Hold: Pause,
        Conflict: TriangleAlert,
        Returned: RotateCcw,
        "Return pending": Clock,
        Voided: Ban,
        "Needs review": AlertOctagon,
        Open: Ticket,
        Optimal: Check,
        High: Thermometer,
        Partial: Clock,
        Fallback: RotateCw,
      } as Record<string, typeof Check>
    )[text] || Minus;
  return (
    <span className="fb-stamp" data-ink={text}>
      <Icon size={15} />
      {text}
    </span>
  );
}
function Chapter({
  n,
  controls,
  children,
  problem,
}: { n: number; controls?: React.ReactNode; problem?: string } & Children) {
  const { mode, off } = useContext(ctx);
  const title = contents[n - 1];
  return (
    <section
      tabIndex={-1}
      className="fb-part"
      aria-labelledby={"heading" + n}
      id={"plate" + n}
    >
      <div className="part-title">
        <div>
          <span className="fb-id">{num(n)}</span>
          <h2 id={"heading" + n}>{title}</h2>
        </div>
        {controls && <div className="fb-tools">{controls}</div>}
      </div>
      {mode === "Error" && (
        <div className="fb-issue" role="alert">
          <TriangleAlert size={18} />
          {problem} · Error specimen
        </div>
      )}
      {mode === "Disabled" && (
        <p className="fb-note">
          <Lock size={15} /> Read only
        </p>
      )}
      {mode === "Loading" ? (
        <div role="status" className="fb-loading">
          <Clock size={18} /> Loading {title.toLowerCase()}
          <div />
          <div />
        </div>
      ) : (
        <fieldset
          className="fb-body"
          disabled={off}
          aria-label={title + " specimen"}
        >
          {children}
        </fieldset>
      )}
    </section>
  );
}
function Pipeline() {
  const [item, change] = useState<Item>("blanket"),
    [frame, set] = useState(4),
    [run, play] = useState(false);
  const { off, reduce } = useContext(ctx);
  const { frames } = capture[item],
    now = frames[frame],
    before = frames[Math.max(frame - 1, 0)],
    from = before.findIndex((v, i) => v > now[i]);
  const [dir, move] = useState(0);
  function jump(k: number) {
    move(Math.abs(k - frame) === 1 ? Math.sign(k - frame) : 0);
    set(k);
    play(false);
  }
  useEffect(() => {
    if (!run || off || frame === 4) return;
    const t = setTimeout(() => {
      move(1);
      set(frame + 1);
      if (frame === 3) play(false);
    }, 1200);
    return () => clearTimeout(t);
  }, [run, off, frame]);
  const delta = from === -1 ? 0 : before[from] - now[from];
  const notes = [
    "Opening stock at three collection points",
    delta + " " + item + "s reserved across three origins",
    "V02 collected 10 " + item + "s at River",
    "V02 delivered 10 " + item + "s to S03",
    "V01 collected " + delta + " " + item + "s at Ridge",
  ];
  return (
    <Chapter
      n={1}
      problem="Stock versions disagree. Refresh before dispatch"
      controls={
        <>
          <div className="fb-switch" role="group" aria-label="Supply type">
            {(["blanket", "jacket"] as const).map((kind) => (
              <button
                key={kind}
                disabled={off}
                aria-pressed={item === kind}
                onClick={() => {
                  change(kind);
                  jump(4);
                  move(0);
                }}
              >
                <Glyph kind={kind} />
                {kind === "blanket" ? "Blankets" : "Jackets"}
              </button>
            ))}
          </div>
          <Action
            onClick={() => {
              if (frame === 4) {
                move(0);
                set(0);
              }
              play(!run);
            }}
          >
            {run ? <Pause /> : frame === 4 ? <RotateCcw /> : <Play />}
            {run ? "Pause" : frame === 4 ? "Replay" : "Play"}
          </Action>
        </>
      }
    >
      <div className="fb-machine">
        <div className="fb-line fb-cap">
          <span>Delhi · All origins</span>
          <span>
            {frames[0][0]} {item}s
          </span>
        </div>
        <div className="fb-belt" key={item}>
          {now.map((v, i) => (
            <div
              className={"fb-stop " + (i === 3 && v ? "arrived" : "")}
              key={i}
            >
              <div className="parcel">
                <Bundle item={item} count={v} warm={i === 3 && !!v} />
                {i < 3 && (
                  <span className="fb-vector">
                    <ArrowRight />
                  </span>
                )}
              </div>
              <div className="fb-track">
                <i />
              </div>
              <div className="fb-qty">
                {i === 3 && dir === 1 && from === 2 && !reduce && (
                  <motion.i
                    key={frame}
                    initial={{ opacity: 0.65 }}
                    animate={{ opacity: 0 }}
                    transition={{ duration: dur.travel, ease: out }}
                  />
                )}
                <Count n={v} />
              </div>
              <div className="fb-cap">
                {i === 3 && <CircleCheck size={14} />}
                {labels[i]}
              </div>
            </div>
          ))}
          {dir !== 0 && !reduce && (
            <motion.div
              className="moving-bale"
              key={frame}
              style={{
                left:
                  (dir < 0
                    ? frames[frame].findIndex(
                        (v, i) => v > frames[frame + 1][i],
                      )
                    : from) *
                    25 +
                  "%",
              }}
              initial={{ x: dir > 0 ? "0%" : "100%", opacity: 0 }}
              animate={{ x: dir > 0 ? "100%" : "0%", opacity: [0, 1, 1, 0] }}
              transition={{ duration: dur.travel, ease: both }}
            >
              <Bundle count={dir < 0 ? 1 : delta} item={item} />
            </motion.div>
          )}
        </div>
        <div className="fb-caption">
          <div role="status">
            <span className="fb-code">{num(frame + 1)} / 05</span>{" "}
            {notes[frame]}
          </div>
          <div className="fb-steps">
            <Action
              name="Previous movement"
              outline
              disabled={frame === 0}
              onClick={() => jump(frame - 1)}
            >
              <ChevronLeft />
            </Action>
            {frames.map((_, i) => (
              <button
                key={i}
                aria-label={"Movement " + (i + 1)}
                aria-pressed={i === frame}
                onClick={() => jump(i)}
                disabled={off}
              >
                <span />
              </button>
            ))}
            <Action
              name="Next movement"
              outline
              disabled={frame === 4}
              onClick={() => jump(frame + 1)}
            >
              <ChevronRight />
            </Action>
          </div>
        </div>
      </div>
    </Chapter>
  );
}
function Thermometers() {
  const [at, pick] = useState(1),
    { mode } = useContext(ctx);
  const readings = zones.map(
    (z) => frozen.scores[z.zone_id as keyof typeof frozen.scores],
  );
  const selected = readings[at],
    held = mode === "Error";
  return (
    <Chapter
      n={2}
      problem="Forecast expired. Ranking paused"
      controls={<span className="fb-code">{source}</span>}
    >
      <div className="fb-weather">
        <div className="fb-tubes">
          {readings.map(({ score, contributions }, i) => (
            <button
              key={i}
              aria-pressed={i === at}
              onClick={() => pick(i)}
              className={!held && score >= 70 ? "fb-hot" : ""}
            >
              <span>
                {held ? (
                  <Pause size={14} />
                ) : score >= 70 ? (
                  <Thermometer size={16} />
                ) : (
                  <Minus size={14} />
                )}
              </span>
              <span>{held ? "Hold" : Math.round(score)}</span>
              <span className="fb-tube">
                {!held &&
                  Object.values(contributions).map((val, j) => (
                    <i key={j} style={{ height: val + "%" }} />
                  ))}
              </span>
              <span>{zones[i].zone_id}</span>
              <span className="fb-spoken">
                {" "}
                · {zones[i].name} ·{" "}
                {held
                  ? "Ranking paused"
                  : score.toFixed(2) +
                    (score >= 70 ? " high priority" : " standard priority")}
              </span>
            </button>
          ))}
        </div>
        <div className="fb-detail">
          <h3>{zones[at].name}</h3>
          <div className="fb-line">
            {held ? (
              <Stamp text="Hold" />
            ) : (
              <>
                <span className="fb-figure">{selected.score.toFixed(2)}</span>
                {selected.score >= 70 ? (
                  <Stamp text="High" />
                ) : (
                  <span className="fb-note">
                    <Thermometer size={16} /> Standard
                  </span>
                )}
              </>
            )}
          </div>
          {held ? (
            <p>
              Older than 3 hours. A fresh reading or documented override is
              required.
            </p>
          ) : (
            Object.entries(selected.contributions).map(([k, v], j) => (
              <div key={k} className="fb-line fb-factor">
                <span>
                  <i>{5 - j}</i> {k}
                </span>
                <code>{v.toFixed(2)}</code>
              </div>
            ))
          )}
        </div>
      </div>
      <p className="fb-fine">
        Each segment adds points to the score. High priority starts at 70. {aid}
      </p>
    </Chapter>
  );
}
function Sheet({
  id,
  title,
  children,
  close,
  bottom = false,
}: {
  id: string;
  title: string;
  close: () => void;
  bottom?: boolean;
} & Children) {
  const d = useRef<HTMLDialogElement>(null),
    { reduce } = useContext(ctx);
  useEffect(() => {
    const el = d.current!,
      prev = document.activeElement;
    el.showModal();
    return () => {
      el.close();
      if (prev instanceof HTMLElement) prev.focus();
    };
  }, []);
  return (
    <dialog
      ref={d}
      className={"fb-dialog " + (bottom ? "fb-bottom" : "")}
      aria-label={title}
      onCancel={close}
      onClick={(e) => {
        if (e.target === d.current) close();
      }}
    >
      <motion.div
        layoutId={reduce ? undefined : id}
        transition={spring}
        className="fb-dock"
      >
        <div className="fb-line">
          <h3>{title}</h3>
          <Action outline name="Close details" onClick={close}>
            <X />
          </Action>
        </div>
        {children}
      </motion.div>
    </dialog>
  );
}
const lifecycle = [
  "Open",
  "Claimed",
  "In transit",
  "Delivered",
  "Needs review",
  "Return pending",
  "Returned",
  "Voided",
];
function Manifest() {
  const [pos, go] = useState(0),
    [show, open] = useState(false),
    { reduce, mode } = useContext(ctx);
  const stage = lifecycle[pos],
    a = [
      "Claim task",
      "Confirm pickup",
      "Confirm handoff",
      "Reset ticket",
      "Request return",
      "Confirm receipt",
      "Reset ticket",
      "Reset ticket",
    ][pos];
  const trip = plan.trips[0];
  const limit = frozen.scenario.volunteers.find(
    (v) => v.volunteer_id === trip.volunteer_id,
  )!.capacity;
  const free = limit - ([1, 2, 4, 5].includes(pos) ? trip.quantity : 0);
  const ticket = (
    <>
      <div className="fb-line">
        <span className="fb-code">O1 / S01 · V01</span>
        <Stamp text={stage} />
      </div>
      <div className="fb-route">
        <Glyph kind="origin" /> Ridge collection point
        <ArrowRight />
        <Glyph kind="shelter" /> North Ridge Shelter
      </div>
      <div className="fb-line">
        <span>
          <span className="fb-figure">{trip.quantity}</span> blankets
        </span>
        <code>{(trip.distance_m / 1000).toFixed(2)} km</code>
      </div>
      <div className="fb-note">
        <svg
          aria-hidden
          width="26"
          height="26"
          viewBox="0 0 26 26"
          strokeWidth="3"
          fill="none"
        >
          <circle cx="13" cy="13" r="10" stroke="var(--edge)" />
          <circle
            cx="13"
            cy="13"
            r="10"
            stroke="var(--blue)"
            pathLength="100"
            strokeDasharray={(free * 100) / limit + " 100"}
            transform="rotate(-90 13 13)"
          />
        </svg>
        {free} of {limit} carrying capacity free
      </div>
    </>
  );
  const primary = (
    <Action
      disabled={mode === "Error"}
      onClick={() => {
        go([1, 2, 3, 0, 5, 6, 0, 0][pos]);
        open(false);
      }}
    >
      {a}
      <ArrowRight />
    </Action>
  );
  return (
    <Chapter
      n={3}
      problem="This task was claimed by V04"
      controls={<span className="fb-cap">Task state study</span>}
    >
      <div className="fb-pair">
        <motion.div
          layoutId={reduce ? undefined : "manifest-sample"}
          className="fb-ticket"
          animate={{ rotate: mode === "Hover" && !reduce ? -1 : 0 }}
          whileHover={reduce ? undefined : { rotate: -1 }}
          transition={spring}
        >
          {ticket}
          <div className="tear">
            <Action outline onClick={() => open(true)}>
              Details <ArrowUpRight />
            </Action>
            {primary}
          </div>
        </motion.div>
        <div>
          <p className="fb-cap">Set task status</p>
          <div className="fb-options">
            {lifecycle.map((s, i) => (
              <button key={s} aria-pressed={i === pos} onClick={() => go(i)}>
                <Stamp text={s} />
              </button>
            ))}
          </div>
          <p className="fb-fine">
            Local preview ·{" "}
            {pos === 5
              ? "Collection point confirms receipt."
              : "Select a stamp to inspect the next action."}
          </p>
        </div>
      </div>
      {show && (
        <Sheet
          id="manifest-sample"
          title="Trip details"
          close={() => open(false)}
          bottom
        >
          {ticket}
          <div className="tear">
            {pos === 1 ? (
              <Action
                outline
                onClick={() => {
                  go(0);
                  open(false);
                }}
              >
                Release
              </Action>
            ) : pos === 2 ? (
              <Action
                outline
                onClick={() => {
                  go(5);
                  open(false);
                }}
              >
                Return
              </Action>
            ) : (
              <span>V01 · Ridge</span>
            )}
            {primary}
          </div>
        </Sheet>
      )}
    </Chapter>
  );
}
function Ledger() {
  const rows = capture.blanket.entries,
    [len, print] = useState(rows.length);
  return (
    <Chapter
      n={4}
      problem="Ledger sequence interrupted"
      controls={
        <Action onClick={() => print(len === rows.length ? 1 : len + 1)}>
          {len === rows.length ? <RotateCcw /> : <ArrowUp />}
          {len === rows.length ? "Restart tape" : "Print next"}
        </Action>
      }
    >
      <div className="fb-tape">
        <div className="fb-line fb-cap">
          <span>Dispatch log · Blankets</span>
          <span>Newest first</span>
        </div>
        <div className="fb-log fb-cap">
          <span>Seq.</span>
          <span>Actor</span>
          <span>Event</span>
          <span>Units</span>
          <span>Ver.</span>
        </div>
        <div aria-live="polite" aria-relevant="additions">
          {rows
            .slice(0, len)
            .reverse()
            .map((r) => (
              <motion.div
                className="fb-log"
                key={r.sequence}
                initial={{ y: -12, opacity: 0 }}
                animate={{ y: 0, opacity: 1 }}
                transition={{ duration: dur.step, ease: out }}
              >
                <span>#{r.sequence}</span>
                <span>{r.actor}</span>
                <span>{r.action}</span>
                <span>{r.quantity}</span>
                <span>v{r.new_version}</span>
              </motion.div>
            ))}
        </div>
      </div>
    </Chapter>
  );
}
function Allocation() {
  const [sel, pick] = useState(1),
    rows = compare.shelters,
    max = Math.max(...rows.map((r) => r.requested));
  const row = rows[sel];
  return (
    <Chapter
      n={5}
      problem="Plans use different snapshots"
      controls={<span className="fb-code">{source}</span>}
    >
      <div className="fb-line fb-legend">
        <span>Proposed blankets</span>
        <span>○ FCFS　● Optimized</span>
      </div>
      {rows.map(
        (
          {
            shelter_id: id,
            fcfs_proposed: f,
            optimized_proposed: o,
            delta_units: d,
          },
          i,
        ) => (
          <button
            key={id}
            className="fb-chart"
            aria-pressed={sel === i}
            onClick={() => pick(i)}
          >
            <code>{id}</code>
            <span className="fb-link">
              <span
                style={{
                  left: (Math.min(f, o) * 100) / max + "%",
                  width: (Math.abs(d) * 100) / max + "%",
                }}
              />
              <i style={{ left: (f * 100) / max + "%" }} />
              <b style={{ left: (o * 100) / max + "%" }} />
              {i === 1 && (
                <svg
                  aria-hidden
                  width="80"
                  height="32"
                  viewBox="0 0 80 32"
                  style={{ left: (o * 100) / max + "%" }}
                >
                  <path
                    d="M6 15 Q32 1 72 15M13 4L5 15l14 2"
                    stroke="currentColor"
                    strokeWidth="2"
                    fill="none"
                  />
                </svg>
              )}
            </span>
            <code>
              {f} → {o}
            </code>
            <span>
              {d > 0 ? (
                <ArrowUpRight />
              ) : d < 0 ? (
                <ArrowDownRight />
              ) : (
                <Equal />
              )}
              {d > 0 ? "+" : ""}
              {d}
            </span>
          </button>
        ),
      )}
      <div className="fb-caption" role="status">
        <span>
          {shelters[sel].name} · {row.requested} requested
        </span>
        <span>
          Proposed {row.fcfs_proposed} → <Count n={row.optimized_proposed} />
          　/　Confirmed {row.confirmed}
        </span>
      </div>
      <p className="fb-fine">
        S02 received no FCFS allocation. The optimized plan proposes 39 of 55
        blankets. A decrease means fewer proposed units at that shelter.
      </p>
    </Chapter>
  );
}
function Markers() {
  const [active, show] = useState<number | null>(null),
    { reduce } = useContext(ctx);
  const coord = ({ lon, lat }: { lat: number; lon: number }) => [
    (lon - 77.027) * 327,
    (28.76 - lat) * 396,
  ];
  const s = active === null ? null : shelters[active],
    r = active === null ? null : compare.shelters[active];
  return (
    <Chapter
      n={6}
      problem="Tile service unavailable. Use shelter names"
      controls={<span className="fb-code">{source}</span>}
    >
      <motion.div
        className="fb-plot"
        onViewportEnter={(e) => e?.target.classList.add("in-view")}
        viewport={{ once: true, amount: 0.25 }}
      >
        <svg aria-hidden viewBox="0 0 100 100" preserveAspectRatio="none">
          {plan.trips.map((t, i) => {
            const a = coord(origins.find((o) => o.origin_id === t.origin_id)!),
              b = coord(shelters.find((x) => x.shelter_id === t.shelter_id)!);
            return (
              <path
                key={i}
                d={"M" + a.join(" ") + "L" + b.join(" ")}
                vectorEffect="non-scaling-stroke"
              />
            );
          })}
        </svg>
        {origins.map((o) => {
          const [left, top] = coord(o);
          return (
            <span
              key={o.origin_id}
              title={o.name}
              style={{ left: left + "%", top: top + "%" }}
            >
              <Glyph kind="origin" />
              {o.origin_id}
            </span>
          );
        })}
        {shelters.map((x, i) => {
          const [left, top] = coord(x),
            high = compare.shelters[i].priority >= 70;
          return (
            <motion.button
              key={i}
              layoutId={reduce ? undefined : x.shelter_id}
              onClick={() => show(i)}
              style={{ left: left + "%", top: top + "%" }}
              className={high ? "fb-hot" : ""}
              aria-label={
                x.shelter_id + " · " + x.name + (high ? " high priority" : "")
              }
            >
              {high && <Thermometer size={14} />}
              <Glyph kind="shelter" size={16} />
              {x.shelter_id}
            </motion.button>
          );
        })}
      </motion.div>
      <div className="fb-caption">
        <span className="fb-note">
          <Route />
          Straight-line, not road routes
        </span>
        <span className="fb-note">
          <Thermometer size={16} />
          High priority · 70+
        </span>
      </div>
      <div className="fb-names">
        {shelters.map((x, i) => (
          <button key={i} onClick={() => show(i)}>
            {x.shelter_id} · {zones[i].name}
          </button>
        ))}
      </div>
      {s && r && (
        <Sheet id={s.shelter_id} title={s.name} close={() => show(null)}>
          <code>
            {s.lat}° N · {s.lon}° E
          </code>
          <div className="fb-line">
            <span className="fb-figure">{r.priority.toFixed(2)}</span>
            {r.priority >= 70 ? <Stamp text="High" /> : "Standard priority"}
          </div>
          <p>{source}</p>
          <p>
            {r.requested} requested · {r.optimized_proposed} proposed ·{" "}
            {r.confirmed} delivered
          </p>
        </Sheet>
      )}
    </Chapter>
  );
}
function Race() {
  const [phase, set] = useState(0),
    { reduce } = useContext(ctx);
  useEffect(() => {
    if (phase !== 1) return;
    const timer = setTimeout(() => set(2), reduce ? 1 : 480);
    return () => clearTimeout(timer);
  }, [phase, reduce]);
  return (
    <Chapter
      n={7}
      problem="Claim conflict. V01 owns the task"
      controls={
        <Action disabled={phase === 1} onClick={() => set(1)}>
          <Play />
          Replay claims
        </Action>
      }
    >
      <p className="fb-note">
        Interaction study · Two volunteers claim the same 50 blankets from Ridge
        to S01. No request is sent.
      </p>
      <div className="fb-race">
        {["V01", "V04"].map((v, i) => (
          <motion.div
            key={v}
            animate={{
              x: reduce
                ? 0
                : phase === 1
                  ? i
                    ? -10
                    : 10
                  : phase === 2 && i
                    ? [0, 5, -5, 3, 0]
                    : 0,
            }}
            transition={{ duration: dur.step, ease: out }}
            className={"fb-ticket " + (phase === 2 && i ? "fb-lost" : "")}
          >
            <div className="fb-line">
              <span className="fb-code">{v}</span>
              <motion.div
                key={phase}
                initial={
                  phase === 2 && !i && !reduce
                    ? { scale: 1.08, rotate: 2 }
                    : false
                }
                animate={{ scale: 1, rotate: phase === 2 && !i ? -3 : 0 }}
                transition={spring}
              >
                <Stamp
                  text={phase === 2 ? (i ? "Conflict" : "Claimed") : "Open"}
                />
              </motion.div>
            </div>
            <div className="tear">O1 → S01 · 50 blankets</div>
            <div
              role={i ? "alert" : "status"}
              aria-live={i ? "assertive" : "polite"}
            >
              {phase === 2
                ? i
                  ? "409 · Claimed by V01. This task is no longer open."
                  : "V01 secured the task. Confirm pickup next."
                : phase
                  ? "Claim submitted"
                  : "Ready to claim"}
            </div>
          </motion.div>
        ))}
      </div>
    </Chapter>
  );
}
function Solver() {
  const [k, stamp] = useState(4),
    { reduce, mode } = useContext(ctx);
  useEffect(() => {
    if (k >= 4) return;
    const t = setTimeout(() => stamp(k + 1), reduce ? 1 : 240);
    return () => clearTimeout(t);
  }, [k, reduce]);
  return (
    <Chapter
      n={8}
      problem="Solve unavailable. Keep the last approved plan"
      controls={
        <Action onClick={() => stamp(0)} disabled={k < 4}>
          <RotateCcw />
          Replay stages
        </Action>
      }
    >
      <p className="fb-note">
        Recorded run · Blankets · Elapsed time per stage. Stamps play at reading
        speed.
      </p>
      <div className="fb-stages" role="status">
        {["Coverage", "Priority", "Distance", "Stable IDs"].map((s, i) => (
          <div key={s}>
            <span>
              {num(i + 1)} / {s}
            </span>
            {mode === "Error" ? (
              <Stamp text="Fallback" />
            ) : i < k ? (
              <motion.div
                initial={{ opacity: 0, scale: reduce ? 1 : 1.08 }}
                animate={{ opacity: 1, scale: 1 }}
                transition={spring}
              >
                <Stamp text="Optimal" />
              </motion.div>
            ) : (
              <span className="fb-note">
                <Clock size={14} /> Waiting
              </span>
            )}
            <code>
              {i < k && mode !== "Error"
                ? capture.blanket.stage_ms[i] + " ms"
                : "—"}
            </code>
          </div>
        ))}
      </div>
      <div className="fb-note">
        <Stamp text="Partial" /> Feasible, not proven optimal
      </div>
      <div className="fb-note">
        <Stamp text="Fallback" /> Keep the last approved plan
      </div>
    </Chapter>
  );
}
function Foundations() {
  const colors = [
      "Cream",
      "Bone",
      "Ink navy",
      "Lake",
      "Coral",
      "High / conflict",
    ],
    values = ["#F4E9D8", "#FCF6ED", "#091F2A", "#134E6F", "#FF8A5B", "#D6402F"];
  return (
    <section
      tabIndex={-1}
      className="fb-part"
      id="plate9"
      aria-labelledby="heading9"
    >
      <div className="part-title">
        <div>
          <span className="fb-id">09</span>
          <h2 id="heading9">Foundations</h2>
        </div>
      </div>
      <div className="fb-chips">
        {colors.map((s, i) => (
          <div key={s}>
            <i style={{ background: values[i] }} />
            {s}
            <code>{values[i]}</code>
          </div>
        ))}
      </div>
      <div className="fb-spec">
        <h3>Typography</h3>
        <div>
          <div className="fb-figure">Yamuna East · 39</div>Manrope / Display 72
          · Figures 48 · Titles 32
          <p style={{ fontSize: 18 }}>Manrope / Dispatch information</p>Lead 18 ·
          Body 16 · Controls 14
          <p>
            <code>Space Mono / S02　28.649° N　77.301° E</code>
          </p>
          <span className="fb-cap">Identifiers 13 · Labels 11</span>
        </div>
      </div>
      <div className="fb-spec">
        <h3>Spacing</h3>
        <div className="fb-space">
          {[4, 8, 12, 16, 24, 32, 48, 72].map((n) => (
            <span key={n}>
              <i style={{ height: n }} />
              {n}
            </span>
          ))}
        </div>
      </div>
      <div className="fb-spec">
        <h3>Corner radius</h3>
        <div className="fb-shapes">
          {["Data · 2", "Control · 6", "Sheet · 16"].map((x, i) => (
            <span key={x} style={{ borderRadius: [2, 6, 16][i] }}>
              {x}
            </span>
          ))}
        </div>
      </div>
      <div className="fb-spec">
        <h3>Symbols</h3>
        <div className="fb-shapes">
          {(["blanket", "jacket", "shelter", "origin"] as const).map((kind) => (
            <span key={kind}>
              <Glyph kind={kind} size={26} />
              {kind}
            </span>
          ))}
        </div>
      </div>
      <div className="fb-spec">
        <h3>Motion</h3>
        <div>
          <p>120 ms feedback · 240 ms state · 480 ms sheet · 800 ms transfer</p>
          <code>Out (.2, .75, .25, 1) · In-out (.65, 0, .35, 1)</code>
          <p>Spring 360 stiffness / 30 damping / 0.8 mass · 40 ms stagger</p>
          <p>Reduced motion keeps the same labels, counts and controls.</p>
        </div>
      </div>
    </section>
  );
}
export default function Manual() {
  const [night, shift] = useState(false),
    [mode, setMode] = useState("Default"),
    [current, mark] = useState(1);
  const [prefers, setPrefers] = useState(false);
  useEffect(() => {
    const query = window.matchMedia("(prefers-reduced-motion: reduce)");
    const sync = () => setPrefers(query.matches);
    sync();
    query.addEventListener("change", sync);
    return () => query.removeEventListener("change", sync);
  }, []);
  const reduce = prefers || mode === "Reduced motion",
    off = ["Disabled", "Loading"].includes(mode);
  useEffect(() => {
    function update() {
      let v = 1;
      contents.forEach((_, i) => {
        if (
          (document.getElementById("plate" + (i + 1))?.getBoundingClientRect()
            .top ?? 999) <= 180
        )
          v = i + 1;
      });
      mark(v);
    }
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, []);
  return (
    <ctx.Provider value={{ mode, reduce, off }}>
      <MotionConfig
        reducedMotion={reduce ? "always" : "never"}
        transition={spring}
      >
        <div
          className="fieldbook"
          data-shift={night ? "night" : "day"}
          data-state={mode}
          data-reduce={reduce}
          id="manual"
        >
          <a className="fb-skip" href="#plate1">
            Skip to components
          </a>
          <div className="fb-mast" role="banner">
            <div className="fb-wrap fb-line">
              <a className="fb-logo" href="#manual">
                <Glyph kind="mark" size={34} />
                WinterShield
              </a>
              <span className="fb-kicker fb-cap">Design system</span>
              <div className="fb-controls">
                <label>
                  <SlidersHorizontal />
                  <select
                    aria-label="Component state"
                    value={mode}
                    onChange={(e) => setMode(e.target.value)}
                  >
                    {states.map((s) => (
                      <option key={s} value={s}>
                        {s === "Default" ? "Default state" : s}
                      </option>
                    ))}
                  </select>
                  <ChevronDown />
                </label>
                <button
                  aria-label={night ? "Day shift" : "Night shift"}
                  onClick={() => shift(!night)}
                >
                  {night ? <Sun /> : <Moon />}
                  <span>{night ? "Day shift" : "Night shift"}</span>
                </button>
              </div>
            </div>
          </div>
          <main className="fb-wrap">
            <div className="fb-cover">
              <div>
                <div className="fb-eyebrow fb-cap">Delhi winter relief</div>
                <h1>Field manual</h1>
                <div className="fb-date">
                  <MapPin size={16} />
                  Delhi, India <i /> 18 Dec 2026
                </div>
              </div>
              <Skyline />
            </div>
            <div className="fb-grid">
              <nav aria-label="Manual contents" className="fb-index">
                <label className="fb-jump">
                  <BookOpen size={16} />{" "}
                  <select
                    aria-label="Jump to a component"
                    value=""
                    onChange={(e) => {
                      const node = document.getElementById(e.target.value);
                      node?.focus();
                      node?.scrollIntoView({ block: "start" });
                    }}
                  >
                    <option disabled value="">
                      Contents · 9 sections
                    </option>
                    {contents.map((x, i) => (
                      <option key={x} value={"plate" + (i + 1)}>
                        {num(i + 1)} · {x}
                      </option>
                    ))}
                  </select>
                  <ChevronDown size={16} />
                </label>
                <div className="fb-cap">Contents</div>
                {contents.map((s, i) => (
                  <a
                    key={s}
                    aria-current={current === i + 1 ? "location" : undefined}
                    href={"#plate" + (i + 1)}
                  >
                    <span>{num(i + 1)}</span>
                    {s}
                  </a>
                ))}
                <p className="fb-cap">
                  <BookOpen size={15} /> Simulated replay
                </p>
              </nav>
              <div className="fb-chapters">
                <Pipeline />
                <Thermometers />
                <Manifest />
                <Ledger />
                <Allocation />
                <Markers />
                <Race />
                <Solver />
                <Foundations />
              </div>
            </div>
          </main>
          <div className="fb-wrap fb-foot" role="contentinfo">
            {aid}
            <a href="#manual">
              Back to top <ArrowUp size={16} />
            </a>
          </div>
        </div>
      </MotionConfig>
    </ctx.Provider>
  );
}
