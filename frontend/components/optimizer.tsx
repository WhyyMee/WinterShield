import { Distribution } from "./distribution";
import { useState } from "react";
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  ResponsiveContainer,
  Tooltip,
  CartesianGrid,
} from "recharts";
import { motion, useReducedMotion } from "framer-motion";
import {
  Check,
  Minus,
  ArrowUpRight,
  ArrowDownRight,
  ChartColumn,
  Route,
  RefreshCw,
  Circle,
  AlertTriangle,
} from "lucide-react";
import type { Work } from "./workspace";
import {
  Conflict,
  command,
  live,
  plan,
  type Plan,
  type API,
  type Item,
} from "../lib/api";
import { Button } from "./ui/button";
import { Count, ErrorBox, Status, Provenance } from "./common";
export async function generate(
  a: API,
  item: Item,
  sequence: number,
  replan = false,
) {
  return plan(
    await a("/v1/plans/preview", {
      ...command(sequence, "Coordinator planning preview"),
      item,
      purpose: replan ? "replan" : "initial",
    }),
  );
}
export async function approve(a: API, p: Plan) {
  if (!p.draft) throw Error("No approvable draft");
  const d = p.draft;
  return a("/v1/plans/approve", {
    ...command(d.version, "Approve reviewed distribution"),
    plan_id: d.plan_id,
    snapshot_version: d.snapshot_version,
  });
}
const stages = ["Minimum coverage", "Priority", "Unit-metres", "Stable order"];
const labels = [
  ["coverage_pp", "high_priority_coverage", "High-priority coverage"],
  ["unmet_units", "unmet_units", "Unmet units"],
  ["distance_m", "distance_m", "Trip distance, km"],
  ["minimum_coverage_bp", "minimum_coverage_bp", "Minimum coverage"],
  ["unit_metres", "unit_metres", "Unit-metres"],
];
function Value({ v, k }: { v: number | "N/A"; k: string }) {
  if (v === "N/A") return <>N/A</>;
  const pct = k.includes("coverage");
  return (
    <>
      <Count
        n={
          k === "distance_m"
            ? v / 1000
            : k === "coverage_pp"
              ? v * 100
              : pct
                ? v / 100
                : v
        }
        decimals={pct ? 2 : k === "distance_m" ? 3 : 0}
      />
      {pct ? "%" : ""}
    </>
  );
}
export function Comparison({ p }: { p: Plan }) {
  const less = useReducedMotion(),
    m = p.comparison;
  if (!m)
    return (
      <div className="notice">
        <AlertTriangle />
        No feasible proposal. Last approved plan ·{" "}
        {p.optimized.last_approved?.plan_id || "None"}. Retry planning.
      </div>
    );
  return (
    <section className="panel stack">
      <h2>
        <ChartColumn />
        FCFS vs optimized
      </h2>
      <p>F10 · Proposed units by shelter · priority threshold ≥ 70</p>
      <div className="row legend">
        <span>
          <i className="f3" />
          FCFS
        </span>
        <span>
          <i className="f0" />
          Optimized
        </span>
      </div>
      <div className="chart" aria-hidden>
        <ResponsiveContainer width="100%" height={244}>
          <BarChart data={p.shelters} accessibilityLayer={false}>
            <CartesianGrid vertical={false} stroke="var(--line)" />
            <XAxis
              dataKey="shelter_id"
              tick={{ fill: "var(--muted)", fontSize: 12 }}
            />
            <YAxis width={36} tick={{ fill: "var(--muted)", fontSize: 12 }} />
            <Tooltip
              contentStyle={{
                background: "var(--panel)",
                border: "1px solid var(--line)",
              }}
              cursor={{ fill: "var(--veil)" }}
            />
            <Bar
              dataKey="fcfs_proposed"
              name="FCFS"
              fill="var(--f3)"
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
            <Bar
              dataKey="optimized_proposed"
              name="Optimized"
              fill="var(--f0)"
              radius={[4, 4, 0, 0]}
              isAnimationActive={false}
            />
          </BarChart>
        </ResponsiveContainer>
      </div>
      <div className="scroll" tabIndex={0}>
        <table>
          <caption>Performance comparison</caption>
          <thead>
            <tr>
              {["Metric", "FCFS", "Optimized", "Delta", "Outcome"].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {labels.map(([k, key, label], i) => {
              const { verdict, delta } = m.delta[k],
                up = verdict === "IMPROVEMENT",
                down = verdict === "REGRESSION",
                Icon = up ? ArrowUpRight : down ? ArrowDownRight : Minus;
              return (
                <tr key={k}>
                  <th>{label}</th>
                  <td>
                    <Value k={k} v={m.fcfs[key]} />
                  </td>
                  <td>
                    <Value k={k} v={m.optimized[key]} />
                  </td>
                  <td>
                    {delta === "N/A"
                      ? delta
                      : (delta > 0 ? "+" : "") +
                        (k === "distance_m"
                          ? delta / 1000
                          : k === "minimum_coverage_bp"
                            ? delta / 100
                            : delta
                        ).toFixed(
                          k === "distance_m"
                            ? 3
                            : k.includes("coverage")
                              ? 2
                              : 0,
                        ) +
                        (k.includes("coverage") ? " pp" : "")}
                  </td>
                  <td>
                    <motion.span
                      initial={{ opacity: 0, y: less ? 0 : 4 }}
                      animate={{ opacity: 1, y: 0 }}
                      transition={{ delay: less ? 0 : i * 0.06 }}
                      className={"tag " + (up ? "good" : down ? "hot" : "")}
                    >
                      <Icon />
                      {verdict}
                    </motion.span>
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
      <div className="scroll" tabIndex={0}>
        <table>
          <caption>Shelter allocation changes</caption>
          <thead>
            <tr>
              {[
                "Shelter",
                "Score",
                "FCFS → proposal",
                "Change",
                "Gap",
                "Confirmed",
              ].map((k) => (
                <th key={k}>{k}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {p.shelters.map((r) => (
              <tr
                key={r.shelter_id}
                className={r.shelter_id === "S02" ? "spot" : ""}
              >
                <th>{r.shelter_id}</th>
                <td>{r.priority?.toFixed(2) ?? r.priority_status}</td>
                <td>
                  {r.fcfs_proposed} →{" "}
                  <Count from={r.fcfs_proposed} n={r.optimized_proposed} />
                </td>
                <td>
                  {r.delta_units > 0 ? "+" : ""}
                  {r.delta_units}
                </td>
                <td>
                  {r.optimized_gap} {r.optimized_reasons.join(", ")}
                </td>
                <td className="warm">{r.confirmed}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
export function Optimizer({ w }: { w: Work }) {
  const [focus, inspect] = useState<number | null>(null);
  const explain = [
    "First, maximize the lowest coverage across reachable shelters with demand. Commitments count toward coverage. The result uses basis points, where 10,000 means 100%.",
    "Keep minimum coverage fixed. Prioritize each additional unit using the shelter score multiplied by 100 and rounded to an integer.",
    "Keep coverage and priority fixed. Minimize units multiplied by straight-line metres, across all proposed trips.",
    "Break remaining ties by minimizing the quantity-weighted rank of origin and shelter IDs in sorted order.",
  ];
  const [pending, set] = useState(""),
    [err, error] = useState<unknown>(),
    [ok, done] = useState(false),
    { report: p, s, a, b } = w;
  async function run(approveNow = false) {
    set(approveNow ? "Approving" : "Running");
    error(null);
    done(false);
    try {
      if (approveNow && p) {
        await approve(a, p);
        done(true);
        w.setReport({ ...p, draft: null });
      } else {
        const seq = (await a("/v1/board")).snapshot_version;
        w.setReport(await generate(a, s.item, seq, w.tasks.length > 0));
      }
    } catch (e) {
      error(e);
    } finally {
      await w.refresh();
      set("");
    }
  }
  const stale = err instanceof Conflict && err.status === 409,
    fallback = p?.optimized.kind === "UNCHANGED";
  return (
    <div className="stack">
      <section className="panel stack">
        <div className="row spread">
          <h2>
            <Route />
            Plan preview
          </h2>
          <Button disabled={!!pending} onClick={() => run()}>
            <RefreshCw />
            {stale
              ? "Refresh and re-plan"
              : fallback
                ? "Retry planning"
                : "Generate optimized plan"}
          </Button>
        </div>
        <Provenance b={b} />
        {!live && (
          <p>
            Frozen solver output · approvals and task changes are local
            simulations.
          </p>
        )}
        <ol className="stages">
          {stages.map((name, i) => {
            const step = p?.optimized.stages[i],
              working = pending === "Running",
              Icon = !working && step?.status === "OPTIMAL" ? Check : Circle;
            return (
              <li key={name} className={working ? "working" : ""}>
                <button
                  onClick={() => inspect(focus === i ? null : i)}
                  aria-expanded={focus === i}
                >
                  <Icon />
                  {i + 1}. {name}
                  <small>
                    {working
                      ? "Pending result"
                      : step
                        ? step.status + " · " + (step.value ?? "—")
                        : "View calculation"}
                  </small>
                </button>
              </li>
            );
          })}
        </ol>
        {focus !== null && (
          <p className="stage-explain" role="status">
            {explain[focus]}
          </p>
        )}
        <Distribution key={s.item + b.snapshot_version} w={w} />
        <div role="status" aria-live="polite">
          {pending ? (
            pending + "…"
          ) : ok ? (
            <Status tone="good" text="Approved · reservations created" />
          ) : p ? (
            <Status
              text={
                fallback ? "FALLBACK to last approved plan" : p.optimized.status
              }
            />
          ) : null}
        </div>
        {stale ? (
          <div className="notice error" role="alert">
            <AlertTriangle />
            Stale plan. Refresh and re-plan. Latest ledger version{" "}
            {b.snapshot_version} ·{" "}
            {b.stock.reduce((n, x) => n + x.available, 0)} available.
            <details>
              <summary>Latest state</summary>
              <pre>{JSON.stringify(err.current || b.stock, null, 2)}</pre>
            </details>
          </div>
        ) : (
          <ErrorBox error={err} />
        )}
        {p && (
          <>
            <p>
              Input version {p.sequence} · {p.source} ·{" "}
              {p.input_sha256.slice(0, 12)}…
            </p>
            {p.optimized.trips.length > 0 && (
              <>
                <div className="scroll" tabIndex={0}>
                  <table>
                    <caption>
                      Proposed trips · separate from confirmed deliveries
                    </caption>
                    <thead>
                      <tr>
                        {[
                          "From",
                          "To",
                          "Item",
                          "Proposed",
                          "Shelter gap",
                          "Reason",
                        ].map((k) => (
                          <th key={k}>{k}</th>
                        ))}
                      </tr>
                    </thead>
                    <tbody>
                      {p.optimized.trips.map((t, i) => (
                        <tr key={i}>
                          <th>{t.origin_id}</th>
                          <td>{t.shelter_id}</td>
                          <td>{t.item}</td>
                          <td>{t.quantity}</td>
                          <td>
                            {
                              p.shelters.find(
                                (x) => x.shelter_id === t.shelter_id,
                              )?.optimized_gap
                            }
                          </td>
                          <td className="reason">{t.reason}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                {p.draft && (
                  <Button
                    disabled={!!pending || stale}
                    onClick={() => run(true)}
                  >
                    <Check />
                    Approve plan
                  </Button>
                )}
              </>
            )}
          </>
        )}
      </section>
      {p && <Comparison p={p} />}
    </div>
  );
}
