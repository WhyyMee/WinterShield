import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { LockKeyhole, Shuffle, Undo2 } from "lucide-react";
import { Button } from "./ui/button";
import { demoReview, plan, live, names, command } from "../lib/api";
import type { Work } from "./workspace";
import type { Load } from "../lib/generated";
import { Form } from "./dashboard";
import { TaskStatus, ErrorBox, Provenance } from "./common";
function Review({ t, w }: { t: Load; w: Work }) {
  const { a, b, s } = w;
  const choices = b.requests
    .filter(
      (r) =>
        b.routes.some(
          (l) =>
            l.reachable &&
            l.shelter_id === r.shelter_id &&
            l.origin_id === t.origin_id,
        ) &&
        (t.collected || r.demand_id === t.demand_id),
    )
    .map((r) => ({
      ...r,
      free:
        r.outstanding -
        r.committed +
        (t.demand_id === r.demand_id ? t.committed : 0),
    }))
    .filter((r) => r.free > 0);
  const [id, set] = useState(t.committed ? t.demand_id : choices[0]?.demand_id),
    dest = choices.find((r) => r.demand_id === id) || choices[0];
  const [err, error] = useState<unknown>(),
    [busy, lock] = useState(false);
  async function change() {
    lock(true);
    try {
      const c = {
        ...command(t.version, "Coordinator reviews affected load"),
        task_id: t.task_id,
      };
      if (t.collected) await a("/v1/tasks/return", c);
      else await a("/v1/tasks/void", c);
      await w.refresh();
    } catch (e) {
      error(e);
    } finally {
      lock(false);
    }
  }
  return (
    <div className="inset stack">
      <div className="row spread">
        <h3>
          {t.shelter_id} · {t.quantity} {s.item}s
        </h3>
        <TaskStatus t={t} />
      </div>
      <p>
        {t.committed} retained · {t.quantity - t.committed} surplus ·{" "}
        {t.collected ? "in transit" : "reserved"}
      </p>
      {dest && live && (
        <Form
          key={dest.demand_id}
          action="Approve destination"
          onSave={async (f) => {
            await a("/v1/tasks/resolve", {
              ...command(t.version, "Approve reviewed destination"),
              task_id: t.task_id,
              destination_request_id: dest.demand_id,
              destination_version: dest.version,
              quantity: Number(f.get("quantity")),
            });
            await w.refresh();
          }}
        >
          <label>
            Destination
            <select
              value={dest.demand_id}
              onChange={(e) => set(e.target.value)}
            >
              {choices.map((d) => (
                <option key={d.demand_id} value={d.demand_id}>
                  {names(s.item, d.shelter_id)} · {d.free} open
                </option>
              ))}
            </select>
          </label>
          <label>
            Approved units
            <input
              name="quantity"
              type="number"
              min={t.collected ? 1 : t.quantity}
              max={Math.min(t.quantity, dest.free)}
              defaultValue={Math.min(t.quantity, dest.free)}
              required
            />
          </label>
        </Form>
      )}
      {!live && <p>Destination approval requires LIVE.</p>}
      {(live || t.collected) && (
        <Button disabled={busy} variant="outline" onClick={change}>
          {t.collected ? "Mark return pending" : "Void reservation"}
        </Button>
      )}
      <ErrorBox error={err} />
    </div>
  );
}
export function Replan({ w }: { w: Work }) {
  const { a, b, s, tasks } = w;
  const q = useQuery({
    queryKey: ["affected", s, b.snapshot_version],
    queryFn: async () => plan(await a("/v1/plans/compare", { item: s.item })),
    enabled: live,
  });
  const locked = tasks.filter((t) => t.status === "DELIVERED"),
    pending = tasks.filter((x) => x.status === "RETURN_PENDING"),
    review = tasks.filter((x) => x.status === "NEEDS_REVIEW");
  return (
    <div className="stack">
      <section className="panel stack">
        <h2>
          <Shuffle />
          Affected quantities
        </h2>
        <Provenance b={b} />
        <p>
          Proposed revisions require coordinator approval. Custody stays with
          the carrier until handoff or physical receipt.
        </p>
        <ErrorBox error={q.error} />
        {q.data?.affected.map((r) => (
          <div className="inset" key={r.task_id}>
            <b>Proposed · load {r.task_id.slice(0, 8)}</b>
            {r.actions.map((x, i) => (
              <p key={i}>
                {x.approve} {x.quantity} {x.demand_id || "at origin"}
              </p>
            ))}
          </div>
        ))}
        {!live && (
          <details>
            <summary>Frozen reduction example · separate run</summary>
            {demoReview[s.item].affected
              .flatMap((x) => x.actions)
              .map((x, i) => (
                <p key={i}>
                  {x.approve} {x.quantity} · {x.demand_id}
                </p>
              ))}
          </details>
        )}
        {review.map((t) => (
          <Review
            key={t.task_id + t.version + b.snapshot_version}
            t={t}
            w={w}
          />
        ))}
        {!review.length && <p>No loads awaiting review.</p>}
        <Button variant="outline" onClick={() => w.go(2)}>
          Review free-stock plan
        </Button>
      </section>
      <section className="panel stack">
        <h2>
          <Undo2 />
          Physical returns
        </h2>
        {!pending.length && <p>No pending receipts.</p>}
        {pending.map((t) => (
          <Form
            key={t.task_id}
            action="Confirm physical receipt"
            onSave={async (f) => {
              await a("/v1/tasks/confirm-return", {
                ...command(t.version, "Origin confirmed physical receipt"),
                task_id: t.task_id,
                origin_id: t.origin_id,
                received: Number(f.get("units")),
              });
              await w.refresh();
            }}
          >
            <label>
              {names(s.item, t.origin_id)} · count all {t.quantity} units
              <input
                type="number"
                name="units"
                required
                min={t.quantity}
                max={t.quantity}
              />
            </label>
          </Form>
        ))}
      </section>
      <section className="panel stack">
        <h2>
          <LockKeyhole />
          Locked deliveries
        </h2>
        {locked.length ? (
          locked.map((t) => (
            <p className="warm" key={t.task_id}>
              {t.shelter_id} · {t.quantity} confirmed · locked
            </p>
          ))
        ) : (
          <p>No completed handoffs.</p>
        )}
        <p>
          {
            tasks.filter((t) =>
              ["OPEN", "CLAIMED", "IN_TRANSIT"].includes(t.status),
            ).length
          }{" "}
          unaffected active loads remain fixed.
        </p>
      </section>
    </div>
  );
}
