import { useState } from "react";
import {
  AlertTriangle,
  ArrowRight,
  MapPin,
  SlidersHorizontal,
  Thermometer,
  FlaskConical,
} from "lucide-react";
import weights from "../../config/score_weights.json";
import teams from "../../config/teams.json";
import type { Work } from "./workspace";
import type { Trial } from "../lib/intake.generated";
import { intake } from "../lib/intake";
import { names } from "../lib/api";
import { Button } from "./ui/button";
import { ErrorBox, Level } from "./common";

const labels = {
  cold: "Cold",
  vulnerability: "Vulnerability",
  unmet: "Unmet share",
  wind: "Wind",
  waiting: "Waiting",
};
const factors = Object.keys(labels) as (keyof typeof labels)[];

function TrialControls({
  w,
  result,
  update,
}: {
  w: Work;
  result?: Trial;
  update: (t?: Trial) => void;
}) {
  const [id, choose] = useState(w.b.stock[0]?.origin_id || "");
  const point = w.b.stock.find((s) => s.origin_id === id);
  const [hold, set] = useState(0);
  const [busy, working] = useState(false);
  const [error, fail] = useState<unknown>();
  if (!point) return null;
  const limit = point.available;
  async function solve() {
    working(true);
    fail(null);
    update();
    try {
      const data = await intake("/v1/plans/scenario", {
        item: w.s.item,
        origin_id: id,
        hold_back: hold,
        request_id: crypto.randomUUID(),
        expected_version: w.b.snapshot_version,
      });
      update(data);
    } catch (e) {
      fail(e);
    } finally {
      working(false);
    }
  }
  return (
    <div className="trial-box">
      <p className="area-label row">
        <FlaskConical /> What if stock is delayed?
      </p>
      <p>
        Hold back supplies at one origin and run CP-SAT against FCFS. This
        simulation cannot reserve stock or be approved.
      </p>
      <div className="trial-fields">
        <label>
          Origin
          <select
            disabled={busy}
            value={id}
            onChange={(e) => {
              choose(e.target.value);
              set(0);
              update();
              fail(null);
            }}
          >
            {w.b.stock.map((s) => (
              <option key={s.origin_id} value={s.origin_id}>
                {s.origin_id} · {s.available} free
              </option>
            ))}
          </select>
        </label>
        <label>
          Hold back · {hold} of {limit}
          <input
            type="range"
            min="0"
            max={limit}
            step="1"
            value={hold}
            disabled={busy || !limit}
            onChange={(e) => {
              set(+e.target.value);
              update();
              fail(null);
            }}
          />
        </label>
        <Button disabled={busy} onClick={solve}>
          {busy ? "Solving…" : "Run simulation"}
          <ArrowRight />
        </Button>
      </div>
      <ErrorBox error={error} />
      {result && (
        <div className="trial-result" role="status">
          <p>
            <b>Simulation · {result.status}</b> · {result.remaining_stock}{" "}
            usable {w.s.item}s
          </p>
          {result.shelters.length ? (
            <p>
              CP-SAT proposes{" "}
              {result.shelters.reduce((n, x) => n + x.optimized_proposed, 0)} ·
              FCFS proposes{" "}
              {result.shelters.reduce((n, x) => n + x.fcfs_proposed, 0)} ·{" "}
              {result.shelters.reduce((n, x) => n + x.optimized_gap, 0)} still
              needed after CP-SAT. Select a shelter to compare.
            </p>
          ) : (
            <p>No feasible result. Try again.</p>
          )}
          <button
            className="link"
            onClick={() => {
              set(0);
              update();
            }}
          >
            Clear simulation
          </button>
        </div>
      )}
    </div>
  );
}
export function Distribution({ w }: { w: Work }) {
  const { b, s, report } = w;
  const [scope, filter] = useState("all");
  const [selected, pick] = useState("");
  const [trial, update] = useState<Trial>();
  const rows = b.requests
    .map((r) => ({ r, z: b.zones.find((z) => z.zone_id === r.zone_id)! }))
    .filter(
      ({ r, z }) =>
        scope === "all" ||
        (scope === "high" && z.priority !== null && z.priority >= 70) ||
        (scope === "need" && r.outstanding > r.committed) ||
        (scope === "held" && z.status === "held"),
    )
    .sort(
      (a, b) =>
        (b.z.priority ?? -1) - (a.z.priority ?? -1) ||
        a.r.shelter_id.localeCompare(b.r.shelter_id),
    );
  const current = rows.find((x) => x.r.shelter_id === selected) ?? rows[0];
  const id = current?.r.shelter_id;
  const z = current?.z,
    r = current?.r;
  const team = teams.find((t) => t.shelters.includes(id));
  const candidate = report?.shelters.find((x) => x.shelter_id === id);
  const simulated = trial?.shelters.find((x) => x.shelter_id === id);
  const links = b.routes
    .filter((q) => q.shelter_id === id && q.reachable)
    .sort((a, b) => a.straight_line_m - b.straight_line_m);
  return (
    <div className="distribution">
      <div className="row spread">
        <h3 className="row">
          <SlidersHorizontal /> Shelter explorer
        </h3>
        <div
          className="row explore-filter"
          role="group"
          aria-label="Filter shelters"
        >
          {Object.entries({
            all: "All",
            high: "High priority",
            need: "Open need",
            held: "Held",
          }).map(([key, label]) => (
            <button
              key={key}
              aria-pressed={scope === key}
              onClick={() => filter(key)}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      {r && z ? (
        <>
          <div
            className="explore-list"
            aria-label="Choose shelter"
            role="group"
          >
            {rows.map(({ r, z }) => (
              <button
                key={r.shelter_id}
                aria-pressed={r.shelter_id === id}
                onClick={() => pick(r.shelter_id)}
                title={names(s.item, r.shelter_id)}
              >
                {r.shelter_id}
                <small>
                  {z.priority?.toFixed(2) ??
                    (z.status === "held" ? "HOLD" : "Met")}
                </small>
              </button>
            ))}
          </div>
          <div className="explore-grid">
            <div className="site-data">
              <div className="row spread">
                <h3>{names(s.item, id)}</h3>
                {z.status === "no_need" ? (
                  <span>Demand met</span>
                ) : (
                  <Level value={z.priority} />
                )}
              </div>
              <p className="row">
                <MapPin />
                {team?.area} · {team?.username} · {team?.volunteers.join(" / ")}
              </p>
              <dl className="area-counts">
                {[
                  ["Requested", r.requested],
                  ["Delivered", r.delivered],
                  ["Committed", r.committed],
                  ["Open need", r.outstanding - r.committed],
                ].map(([k, n]) => (
                  <div key={k}>
                    <dt>{k}</dt>
                    <dd className={k === "Delivered" ? "warm" : ""}>{n}</dd>
                  </div>
                ))}
              </dl>
              <p>
                {links.length
                  ? "Reachable · " +
                    links
                      .map(
                        (q) =>
                          q.origin_id +
                          " " +
                          (q.straight_line_m / 1000).toFixed(2) +
                          " km",
                      )
                      .join(" / ")
                  : "No reachable origin"}
              </p>
              <small>Straight-line distances, not road routes</small>
              {candidate && (
                <p className="explore-proposal">
                  Plan · {candidate.optimized_proposed} proposed ·{" "}
                  {candidate.optimized_gap} gap
                </p>
              )}
              {simulated && (
                <p className="explore-proposal" role="status">
                  Simulation · CP-SAT {simulated.optimized_proposed} · FCFS{" "}
                  {simulated.fcfs_proposed} · Gap {simulated.optimized_gap}
                </p>
              )}
            </div>
            <div className="factor-readout">
              <p className="area-label row">
                <Thermometer /> {z.zone_id} · {z.status} ·{" "}
                {z.priority === null
                  ? "No automatic score"
                  : z.priority.toFixed(2) + " / 100"}
              </p>
              {z.status === "manual" ? (
                <p>Manual priority · {z.manual_reason}</p>
              ) : z.priority === null ? (
                <p className="row">
                  <AlertTriangle />
                  {z.issues.join(" · ") || "No outstanding demand"}
                </p>
              ) : (
                factors.map((k) => (
                  <div key={k} className="factor-line">
                    <span>{labels[k]}</span>
                    <span className="factor-track">
                      <i
                        style={{
                          width: (100 * z.contributions[k]) / weights[k] + "%",
                        }}
                      />
                    </span>
                    <span>
                      {z.contributions[k]?.toFixed(2) ?? "—"} / {weights[k]}
                    </span>
                  </div>
                ))
              )}
              <details>
                <summary>How priority is calculated</summary>
                <p>
                  Each factor is limited to 0–1, then multiplied by its weight.
                  The five contributions add up to the score before rounding.
                </p>
                <p>
                  Cold = (15 − minimum °C) / 15. Vulnerability uses the zone
                  index. Unmet share = outstanding / requested. Wind = peak km/h
                  / 40. Waiting = hours / 48.
                </p>
                <p>
                  12-hour minimum {z.min_c_12h ?? "—"} °C · peak wind{" "}
                  {z.max_wind_kmh_12h ?? "—"} km/h · vulnerability{" "}
                  {z.vulnerability ?? "—"} · waiting{" "}
                  {z.wait_hours?.toFixed(1) ?? "—"} h.
                </p>
              </details>
            </div>
          </div>
        </>
      ) : (
        <p role="status">No shelters match this filter.</p>
      )}
      {w.cloud && <TrialControls w={w} result={trial} update={update} />}
    </div>
  );
}
