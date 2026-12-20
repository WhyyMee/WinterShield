import { CloudForecast } from "./cloud-ledger";
import { useState } from "react";
import {
  Boxes,
  Building2,
  CheckCircle2,
  ClipboardEdit,
  CloudSun,
  ListOrdered,
  Plus,
  ChevronRight,
  ShieldCheck,
  AlertTriangle,
  ArrowRight,
  PackageCheck,
} from "lucide-react";
import { Button } from "./ui/button";
import { Sheet } from "./ui/sheet";
import { summary, command, live, names, time, fixtures } from "../lib/api";
import {
  Count,
  Pipeline,
  ErrorBox,
  Level,
  Status,
  ScoreNote,
  Provenance,
} from "./common";
import type { Work } from "./workspace";
import type { Report, Zone } from "../lib/generated";
export function Form({
  onSave,
  children,
  disabled = false,
  action,
}: {
  onSave: (f: FormData) => Promise<unknown>;
  children: React.ReactNode;
  disabled?: boolean;
  action: string;
}) {
  const [busy, set] = useState(false),
    [err, error] = useState<unknown>(),
    [done, success] = useState(false);
  return (
    <form
      className="stack"
      onSubmit={async (e) => {
        e.preventDefault();
        if (busy) return;
        const data = new FormData(e.currentTarget);
        set(true);
        error(null);
        success(false);
        try {
          await onSave(data);
          success(true);
        } catch (e) {
          error(e);
        } finally {
          set(false);
        }
      }}
    >
      {children}
      <ErrorBox error={err} />
      {done && (
        <div role="status" className="notice">
          <CheckCircle2 />
          Recorded. Latest state requested.
        </div>
      )}
      <Button disabled={disabled || busy}>{busy ? "Saving…" : action}</Button>
    </form>
  );
}
export const note = (
  <label>
    Reason
    <input
      name="note"
      maxLength={240}
      required
      pattern=".*\S.*"
      placeholder="Describe the change"
    />
  </label>
);
function Edits({ w, donate }: { w: Work; donate: boolean }) {
  const { b, s, a } = w,
    item = s.item,
    sites = fixtures[item].scenario.shelters,
    [id, set] = useState(sites[0].shelter_id),
    r = b.requests.find((x) => x.shelter_id === id);
  return (
    <Form
      key={id}
      action={
        donate ? "Record donation" : r ? "Revise demand" : "Create demand"
      }
      disabled={!live}
      onSave={async (f) => {
        const n = Number(f.get("n")),
          reason = String(f.get("note")).trim();
        if (!reason || !Number.isSafeInteger(n))
          throw Error("Enter a whole quantity and reason.");
        if (donate) {
          const origin_id = String(f.get("origin"));
          await a("/v1/stock/adjust", {
            ...command(
              b.stock.find((x) => x.origin_id === origin_id)?.version || 0,
              reason,
            ),
            item,
            quantity: n,
            direction: "add",
            origin_id,
          });
        } else
          await a("/v1/requests/revise", {
            ...command(r?.version || 0, reason),
            item,
            shelter_id: id,
            zone_id: sites.find((x) => x.shelter_id === id)!.zone_id,
            report_time: b.as_of,
            requested_total: n,
          });
        await w.refresh();
      }}
    >
      {!live && (
        <div className="notice">
          <ShieldCheck />
          Frozen inputs. Use LIVE to save changes.
        </div>
      )}
      {donate ? (
        <label>
          Collection point
          <select name="origin">
            {b.stock.map((x) => (
              <option key={x.origin_id} value={x.origin_id}>
                {names(item, x.origin_id)}
              </option>
            ))}
          </select>
        </label>
      ) : (
        <>
          <label>
            Shelter
            <select value={id} onChange={(e) => set(e.target.value)}>
              {sites.map((x) => (
                <option key={x.shelter_id} value={x.shelter_id}>
                  {x.shelter_id} · {x.name}
                </option>
              ))}
            </select>
          </label>
          <p>
            Revision {r?.revision || 0} · {r?.delivered || 0} confirmed ·{" "}
            {r?.committed || 0} committed
          </p>
          <p>Report time · {time(b.as_of)}</p>
        </>
      )}
      <label>
        {donate ? "Additional" : "Total requested"} {item}s
        <input
          name="n"
          type="number"
          step="1"
          min={donate ? 1 : r?.delivered || 0}
          defaultValue={donate ? "" : r?.requested}
          required
        />
      </label>
      {note}
    </Form>
  );
}
const factors = ["cold", "vulnerability", "unmet", "wind", "waiting"];
function Zones({ w }: { w: Work }) {
  return (
    <section className="panel zones stack" id="priorities" tabIndex={-1}>
      <h2>
        <ListOrdered />
        Zone priority
      </h2>
      <Provenance b={w.b} />
      <div className="legend row">
        {factors.map((k, i) => (
          <span key={k}>
            <i className={"f" + i} />
            {k}
          </span>
        ))}
      </div>
      <div>
        {[...w.b.zones]
          .sort((a, b) => (b.priority ?? -1) - (a.priority ?? -1))
          .map((z, i) => (
            <details key={z.zone_id}>
              <summary>
                <span className="rank">{String(i + 1).padStart(2, "0")}</span>
                <span className="grow">
                  {names(w.s.item, z.zone_id)}
                  <span className="segments">
                    {factors.map((k, j) => (
                      <i
                        key={k}
                        className={"f" + j}
                        style={{ width: (z.contributions[k] || 0) + "%" }}
                      />
                    ))}
                  </span>
                </span>
                {z.status === "no_need" ? (
                  <Status text="No need" />
                ) : (
                  <Level value={z.priority} />
                )}
                <ChevronRight />
              </summary>
              <div className="inset">
                <p>
                  {z.zone_id} · {z.status} · {z.min_c_12h ?? "—"} °C min ·{" "}
                  {z.max_wind_kmh_12h ?? "—"} km/h max ·{" "}
                  {z.wait_hours?.toFixed(1) ?? "—"} h waiting
                </p>
                {z.manual_reason || z.issues.join(" ")}
                <p>
                  {factors
                    .map(
                      (k) => k + " " + (z.contributions[k]?.toFixed(2) ?? "—"),
                    )
                    .join(" · ")}
                </p>
              </div>
            </details>
          ))}
      </div>
      <ScoreNote />
    </section>
  );
}
export function Dashboard({ w }: { w: Work }) {
  const { b, s } = w,
    { buckets, stock, outstanding, committed } = summary(b),
    [form, open] = useState(""),
    [check, result] = useState<Report>(),
    [err, error] = useState<unknown>();
  const gap = Math.max(0, outstanding - committed - buckets[0]);
  return (
    <div className="dashboard">
      <div className="stack self-start">
        <section className="panel stack" id="inventory" tabIndex={-1}>
          <div className="row spread">
            <h2>
              <Boxes />
              Inventory flow
            </h2>
            <Button variant="outline" onClick={() => open("Add donation")}>
              <Plus />
              Add donation
            </Button>
          </div>
          <Pipeline values={buckets} />
          <div className="row spread">
            <span className="row small">
              <PackageCheck />
              Net donations <b>{stock}</b>
            </span>
            <button
              className="link"
              onClick={async () => {
                try {
                  result(await w.a("/v1/reconcile"));
                  error(null);
                } catch (e) {
                  error(e);
                }
              }}
            >
              <ShieldCheck />
              Reconcile
            </button>
          </div>
          <ErrorBox error={err} />
          {check && (
            <div className="notice" role="status">
              {check.ok ? <CheckCircle2 /> : <AlertTriangle />}
              {check.sequence !== b.snapshot_version
                ? "Inventory changed. Reconcile again."
                : check.ok
                  ? stock +
                    " = " +
                    buckets.join(" + ") +
                    (live ? " · Ledger verified" : " · Mock balance verified")
                  : check.problems.join(", ")}
            </div>
          )}
          <div
            className="scroll inventory-table"
            tabIndex={0}
            role="region"
            aria-label="Stock by collection point"
          >
            <table>
              <caption>Collection points</caption>
              <thead>
                <tr>
                  {[
                    "Origin",
                    "Available",
                    "Reserved",
                    "In transit",
                    "Delivered",
                  ].map((k) => (
                    <th key={k}>{k}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {b.stock.map((x) => (
                  <tr key={x.origin_id}>
                    <th>
                      {names(s.item, x.origin_id).replace(
                        " collection point",
                        "",
                      )}{" "}
                      <small>{x.origin_id}</small>
                    </th>
                    <td>
                      <span aria-hidden>Available</span>
                      {x.available}
                    </td>
                    <td>
                      <span aria-hidden>Reserved</span>
                      {x.reserved}
                    </td>
                    <td>
                      <span aria-hidden>In transit</span>
                      {x.in_transit}
                    </td>
                    <td className="warm">
                      <span aria-hidden>Delivered</span>
                      {x.delivered}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
        <section className="panel stack" id="demand" tabIndex={-1}>
          <div className="row spread">
            <h2>
              <Building2 />
              Shelter demand
            </h2>
            <Button
              variant="outline"
              onClick={() => open("Create or revise demand")}
            >
              <ClipboardEdit />
              Update demand
            </Button>
          </div>
          <div className="numbers">
            {[outstanding, committed, gap].map((n, i) => (
              <div key={i}>
                <strong>
                  <Count n={n} />
                </strong>
                {["Outstanding", "Committed", "Stock shortfall"][i]}
              </div>
            ))}
          </div>
          <div className="track">
            <i
              style={{
                transform:
                  "scaleX(" +
                  Math.min(1, (committed + buckets[0]) / (outstanding || 1)) +
                  ")",
              }}
            />
          </div>
          <div className="row spread">
            <p>
              {b.requests.length} shelters · {buckets[0]} free {s.item}s
            </p>
            <button className="link" onClick={() => w.go(2)}>
              Open optimizer
              <ArrowRight />
            </button>
          </div>
          <details>
            <summary>
              Outstanding requests
              <ChevronRight />
            </summary>
            {b.requests.map((r) => (
              <div key={r.shelter_id} className="line spread row">
                <span>
                  {r.shelter_id} · {names(s.item, r.shelter_id)}
                </span>
                <b>
                  {r.outstanding} / {r.requested}
                </b>
              </div>
            ))}
          </details>
        </section>
      </div>
      <Zones w={w} />
      {form && (
        <Sheet title={form} close={() => open("")}>
          <Edits w={w} donate={form === "Add donation"} />
        </Sheet>
      )}
    </div>
  );
}
function Manual({ w, z }: { w: Work; z: Zone }) {
  return (
    <Form
      disabled={!live}
      action="Document priority"
      onSave={async (f) => {
        await w.a("/v1/zones/review", {
          ...command(z.version, String(f.get("note")).trim()),
          zone_id: z.zone_id,
          score: Number(f.get("score")),
          valid_until: new Date(
            Math.max(Date.now(), Date.parse(w.b.as_of)) + 3 * 3600000,
          ).toISOString(),
        });
        await w.refresh();
      }}
    >
      <h3>
        {names(w.s.item, z.zone_id)} <Status tone="hot" text="HOLD" />
      </h3>
      <p>{z.issues.join(" ")}</p>
      <label>
        Manual score · valid for 3 hours
        <input
          type="number"
          name="score"
          step=".01"
          min="0"
          max="100"
          required
        />
      </label>
      {note}
      {!live && <p>Use LIVE to submit the review.</p>}
    </Form>
  );
}
export function Held({ w }: { w: Work }) {
  const held = w.b.zones.filter((z) => z.status === "held"),
    [example, show] = useState(false);
  return (
    <section className="panel stack">
      <h2>
        <CloudSun />
        Forecast and holds
      </h2>
      <Provenance b={w.b} />
      <p>
        {held.length} held zones · Missing scores are excluded from automatic
        planning.
      </p>
      {w.cloud ? (
        <CloudForecast w={w} />
      ) : live ? (
        <div className="row">
          <Button onClick={() => w.reset(true)}>New run with Open-Meteo</Button>
          <Button variant="outline" onClick={() => w.reset(false)}>
            New replay run
          </Button>
        </div>
      ) : (
        <Button variant="outline" onClick={() => show(!example)}>
          View missing forecast example
        </Button>
      )}
      {example && (
        <div className="inset">
          <p>Training example only · frozen plan unchanged</p>
          <Manual
            w={w}
            z={{
              ...w.b.zones[1],
              priority: null,
              status: "held",
              issues: ["Missing 12-hour forecast."],
            }}
          />
        </div>
      )}
      {held.map((z) => (
        <Manual key={z.zone_id} w={w} z={z} />
      ))}
      {w.b.zones
        .filter((z) => z.status === "manual")
        .map((z) => (
          <p key={z.zone_id}>
            {z.zone_id} · Manual {z.priority} · {z.manual_reason} · expires{" "}
            {time(z.manual_until)}
          </p>
        ))}
      <ScoreNote />
    </section>
  );
}
