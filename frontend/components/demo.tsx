import { useState } from "react";
import { motion, useReducedMotion } from "framer-motion";
import {
  Play,
  Circle,
  Check,
  Users,
  TriangleAlert,
  BookOpen,
  RotateCcw,
} from "lucide-react";
import {
  api,
  command,
  Conflict,
  live,
  people,
  plan,
  summary,
  type Session,
  type Role,
  type Plan,
} from "../lib/api";
import { generate, approve, Comparison } from "./optimizer";
import { Button } from "./ui/button";
import type { Work } from "./workspace";
import type { Entry, Load } from "../lib/generated";
import { Pipeline, ErrorBox, Status } from "./common";
const pair = ["V01", "V04"] as const;
const steps = [
  "Reset scenario",
  "Load shortage",
  "Run comparison",
  "Approve plan",
  "Race two claims",
  "Confirm pickup",
  "Reduce request",
  "Reconcile ledger",
];
type Run = {
  s: Session;
  idx: number;
  log: string[];
  proposal?: Plan;
  win?: Role;
  lost?: string;
  load?: Load;
  ledger?: Entry[];
};
export function Demo({ w }: { w: Work }) {
  const [r, update] = useState<Run>({ s: w.s, idx: 0, log: [] }),
    [busy, lock] = useState(false),
    [err, error] = useState<unknown>(),
    less = useReducedMotion();
  async function step(prev: Run, k: number) {
    const data: Run = k === 0 ? { s: w.reset(), idx: 0, log: [] } : { ...prev };
    const a = api(data.s),
      item = data.s.item;
    const b = await a("/v1/board"),
      { buckets, outstanding } = summary(b);
    let line = "";
    switch (k) {
      case 0:
        line = "Fresh isolated " + item + " run";
        break;
      case 1:
        line =
          buckets[0] +
          " available / " +
          outstanding +
          " requested · " +
          (outstanding - buckets[0]) +
          " short";
        break;
      case 2: {
        const c = plan(await a("/v1/plans/compare", { item }));
        data.proposal = await generate(a, item, c.sequence);
        if (!data.proposal.draft)
          throw Error("No draft. Check the planner status.");
        line =
          "S02 · " +
          c.shelters.find((x) => x.shelter_id === "S02")?.optimized_proposed +
          " proposed · " +
          c.optimized.status;
        break;
      }
      case 3: {
        const result = await approve(a, data.proposal!);
        data.load = result.tasks
          .filter(
            (t) =>
              t.origin_id === "O1" && t.quantity <= 50 && t.status === "OPEN",
          )
          .sort(
            (x, y) =>
              y.quantity - x.quantity ||
              x.shelter_id.localeCompare(y.shelter_id),
          )[0];
        if (!data.load) throw Error("No shared eligible task.");
        line = result.tasks.length + " open tasks";
        break;
      }
      case 4: {
        const t = data.load!;
        const both = await Promise.allSettled(
          pair.map((id) =>
            api(data.s, id)("/v1/tasks/claim", {
              ...command(t.version, "Concurrent demo claim"),
              task_id: t.task_id,
            }),
          ),
        );
        const i = both.findIndex((x) => x.status === "fulfilled"),
          winner = both[i],
          loser = both[1 - i];
        if (
          i < 0 ||
          winner.status !== "fulfilled" ||
          loser.status !== "rejected" ||
          !(loser.reason instanceof Conflict) ||
          loser.reason.status !== 409 ||
          loser.reason.current?.task_id !== t.task_id
        )
          throw Error(
            "Race did not produce one success and one current-task conflict.",
          );
        data.win = pair[i];
        data.load = winner.value.tasks[0];
        data.lost =
          "409 · " +
          loser.reason.current.status +
          " · task " +
          t.task_id.slice(0, 8) +
          " · " +
          t.shelter_id +
          " · " +
          t.quantity +
          " units · v" +
          loser.reason.current.version;
        line = people[data.win] + " claimed " + t.quantity + " units";
        break;
      }
      case 5: {
        const t = data.load!;
        data.load = (
          await api(data.s, data.win)("/v1/tasks/pickup", {
            ...command(t.version, "Demo pickup"),
            task_id: t.task_id,
          })
        ).tasks[0];
        line = t.quantity + " in transit to " + t.shelter_id;
        break;
      }
      case 6: {
        const t = data.load!,
          d = b.requests.find((x) => x.shelter_id === t.shelter_id)!;
        await a("/v1/requests/revise", {
          ...command(d.version, "Reduce after pickup"),
          shelter_id: d.shelter_id,
          zone_id: d.zone_id,
          item,
          requested_total: t.quantity - 10,
          report_time: b.as_of,
        });
        line =
          d.shelter_id +
          " requests " +
          (t.quantity - 10) +
          " · 10 surplus in transit";
        break;
      }
      case 7: {
        const v = await a("/v1/reconcile");
        data.ledger = await a("/v1/ledger");
        if (!v.ok) throw Error(v.problems.join(" "));
        line = "Balanced · " + buckets.join(" + ") + " = " + summary(b).stock;
        break;
      }
    }
    data.idx = k + 1;
    data.log = [...data.log, line];
    update(data);
    await w.refresh();
    return data;
  }
  async function play(k: number, all = false) {
    lock(true);
    error(null);
    try {
      let state = r;
      for (let i = k; i < (all ? 8 : k + 1); i++) {
        state = await step(state, i);
        if (all && !less) await new Promise((ok) => setTimeout(ok, 750));
      }
    } catch (e) {
      error(e);
    } finally {
      lock(false);
    }
  }
  return (
    <div className="stack">
      <section className="panel stack">
        <div className="row spread">
          <h2>
            <Play />
            Guided dispatch
          </h2>
          <Button disabled={busy} onClick={() => play(0, true)}>
            <Play />
            Run demo
          </Button>
        </div>
        <p>
          {live
            ? "Signed FastAPI actions · new in-memory run"
            : "Frozen replay · simulated actions and conflicts"}
          . Reset starts a separate run without deleting earlier ledgers.
        </p>
        <Pipeline values={summary(w.b).buckets} />
        <div className="grid md:grid-cols-2 gap-3">
          {steps.map((name, i) => (
            <div key={name} className="stack inset">
              <Button
                disabled={busy || (i !== r.idx && i !== 0)}
                variant={i === r.idx ? "default" : "outline"}
                onClick={() => play(i)}
              >
                {i === 0 ? (
                  <RotateCcw />
                ) : r.idx > i ? (
                  <Check />
                ) : (
                  <Circle aria-hidden/>
                )}
                {name}
              </Button>
              {r.log[i] && <p>{r.log[i]}</p>}
            </div>
          ))}
        </div>
        <div role="status" aria-live="polite">
          {busy ? "Processing · " : ""}
          {r.log.at(-1)}
        </div>
        <ErrorBox error={err} />
      </section>
      <section className="panel stack">
        <h2>
          <Users />
          Claim race
        </h2>
        <div className="grid grid-cols-2 gap-3">
          {pair.map((v, i) => (
            <motion.div
              key={v}
              className={"inset stack " + (v === r.win ? "winner" : "")}
              animate={
                less
                  ? {}
                  : r.win
                    ? v === r.win
                      ? { x: 0 }
                      : { x: [0, 5, -5, 3, -3, 0] }
                    : busy && r.idx === 4
                      ? { x: i ? -9 : 9 }
                      : { x: 0 }
              }
            >
              <b>{people[v]}</b>
              {v === r.win ? (
                <Status text="Winner" tone="warm" />
              ) : r.win ? (
                <div role="alert" aria-live="assertive" className="error">
                  <TriangleAlert />
                  Conflict · {r.lost}
                </div>
              ) : (
                <p>Ready at O1</p>
              )}
            </motion.div>
          ))}
        </div>
        {r.idx >= 7 && (
          <Button variant="outline" onClick={() => w.go(3)}>
            Review affected loads
          </Button>
        )}
      </section>
      {r.ledger && (
        <section className="panel stack">
          <h2>
            <BookOpen />
            Ledger · {r.ledger.length} entries
          </h2>
          {[...r.ledger].reverse().map((e) => (
            <div key={e.sequence} className="row spread line">
              <b>
                #{e.sequence} · {e.action}
              </b>
              <span>
                {e.actor} · {e.quantity} units
              </span>
            </div>
          ))}
        </section>
      )}
      {r.proposal && <Comparison p={r.proposal} />}
    </div>
  );
}
