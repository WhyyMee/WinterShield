import {
  client,
  type Board,
  type Load,
  type Zone,
  type Comparison,
  type Entry,
  type Transport,
} from "./generated";
import bs from "../../results/phase3/blanket/planning/snapshot.json";
import bc from "../../results/phase3/blanket/planning/comparison.json";
import bo from "../../results/phase3/blanket/planning/optimized.json";
import bf from "../../results/phase3/blanket/planning/fcfs.json";
import js from "../../results/phase3/jacket/planning/snapshot.json";
import jc from "../../results/phase3/jacket/planning/comparison.json";
import jo from "../../results/phase3/jacket/planning/optimized.json";
import jf from "../../results/phase3/jacket/planning/fcfs.json";
import br from "../../results/phase3/blanket/reduction/comparison.json";
import jr from "../../results/phase3/jacket/reduction/comparison.json";

export const live = process.env.NEXT_PUBLIC_MODE === "LIVE";
export const disclaimer =
  "Planning aid only. Not validated for medical or emergency use. All shelters, volunteers and demand are simulated.";
export const replay = "SIMULATED REPLAY, 18 Dec 2026";
export type Item = "blanket" | "jacket";
export type Role = "dispatcher" | `V${string}`;
export function cloudActor() {
  if (typeof document === "undefined") return null;
  return document.querySelector<HTMLMetaElement>('meta[name="ws-actor"]')?.content as Role | undefined;
}
export const people: Record<Role, string> = {
  dispatcher: "Coordinator",
  V01: "Volunteer 1 · V01",
  V04: "Volunteer 2 · V04",
};
export const fixtures = { blanket: bs, jacket: js };
export function names(i: Item, id: string) {
  let d = fixtures[i].scenario;
  return (
    d.shelters.find((s) => s.shelter_id === id)?.name ||
    d.collection_points.find((o) => o.origin_id === id)?.name ||
    d.zones.find((z) => z.zone_id === id)?.name ||
    id
  );
}
export const demoReview = { blanket: br, jacket: jr };
type Metric = number | "N/A";
type Scores = Record<string, Metric>;
export type Plan = Omit<
  Comparison,
  "optimized" | "comparison" | "shelters" | "affected"
> & {
  optimized: {
    status: string;
    kind: string;
    retry: boolean;
    stages: { name: string; status: string; value: number | null }[];
    trips: typeof bo.trips;
    last_approved?: { plan_id: string } | null;
    held?: { shelter_id: string; reason: string }[];
    unreachable?: { shelter_id: string; reason: string }[];
  };
  comparison: null | {
    fcfs: Scores;
    optimized: Scores;
    delta: Record<string, { delta: Metric; verdict: string }>;
  };
  shelters: (Omit<(typeof bc.shelters)[number], "priority"> & {
    priority: number | null;
  })[];
  affected: {
    task_id: string;
    surplus: number;
    quantity: number;
    actions: {
      approve: string;
      demand_id?: string;
      quantity: number;
      destination_version: number;
    }[];
  }[];
};
export function plan(v: Comparison): Plan {
  if (
    !Array.isArray(v.optimized.stages) ||
    !Array.isArray(v.optimized.trips) ||
    !Array.isArray(v.shelters)
  )
    throw Error("Unrecognized planner response");
  return v as unknown as Plan;
}
export function command(expected_version: number, reason: string) {
  return { expected_version, reason, request_id: crypto.randomUUID() };
}
export class Conflict extends Error {
  constructor(
    public status: number,
    message: string,
    public current?: Record<string, unknown>,
  ) {
    super(message);
  }
}
export interface Auth {
  token: (who: Role) => Promise<string>;
}
export const local: Auth = {
  async token(who) {
    const data = document.querySelector<HTMLMetaElement>(
      'meta[name="wintershield-dev"]',
    )?.content;
    const token = data && JSON.parse(data)[who];
    if (!token)
      throw Error(
        "Start the local demo with python -m scripts.web_demo and open its page.",
      );
    return token;
  },
};
export const cognito = (getAccessToken: () => Promise<string>): Auth => ({
  token: getAccessToken,
});
export type Session = { item: Item; run: string; weather: boolean };
export function api(s: Session, who: Role = "dispatcher", auth: Auth = local) {
  const send: Transport = async (path, method, body) => {
    const res = await fetch(path, {
      method,
      headers: {
        "Content-Type": "application/json",
        ...(cloudActor() ? { "X-WS-Item": s.item } : {
          Authorization: "Bearer " + (await auth.token(who)),
          "X-Demo-Run": s.run,
          "X-Demo-Item": s.item,
          "X-Demo-Weather": s.weather ? "open" : "replay",
        }),
      },
      body: body ? JSON.stringify(body) : undefined,
      cache: "no-store",
    });
    if (res.status === 401 && cloudActor()) {
      window.location.replace("/");
      throw Error("Session expired. Sign in again.");
    }
    const value = await res.json();
    if (!res.ok)
      throw new Conflict(
        res.status,
        typeof value.detail === "string"
          ? value.detail
          : JSON.stringify(value.detail),
        value.current,
      );
    return value;
  };
  return client(live ? send : mock(s, who));
}
export type API = ReturnType<typeof api>;
export function summary(b: Board) {
  return {
    buckets: (
      ["available", "reserved", "in_transit", "delivered"] as const
    ).map((k) => b.stock.reduce((a, x) => a + x[k], 0)),
    outstanding: b.requests.reduce((a, x) => a + x.outstanding, 0),
    committed: b.requests.reduce((a, x) => a + x.committed, 0),
    stock: b.stock.reduce((a, x) => a + x.net_donations, 0),
  };
}
export function source(b: Board) {
  const z = b.zones.find((x) => x.source);
  return z?.source === "SIMULATED REPLAY"
    ? replay
    : z?.source || "No forecast · HOLD";
}
export function time(v: string | null) {
  return v
    ? new Date(v).toLocaleString("en-IN", {
        timeZone: "Asia/Kolkata",
        day: "numeric",
        month: "short",
        hour: "2-digit",
        minute: "2-digit",
        hour12: false,
      }) + " IST"
    : "Not fetched";
}
function initial(item: Item) {
  const snap = fixtures[item],
    d = snap.scenario;
  const zones: Zone[] = Object.values(snap.scores).map((x) => ({
    zone_id: x.zone_id,
    version: 1,
    status: "replay",
    priority: x.score,
    issues: [],
    source: x.source,
    fetched_at: x.fetched_at,
    forecast_start: x.forecast_start,
    manual_reason: null,
    manual_until: null,
    contributions: x.contributions,
    ...x.inputs,
  }));
  const b: Board = {
    simulated: true,
    as_of: d.as_of,
    snapshot_version: 1,
    disclaimer,
    points: [],
    routes: Object.entries(d.reachability).flatMap(([origin_id, row]) =>
      Object.entries(row).map(([shelter_id, v]) => ({
        origin_id,
        shelter_id,
        ...v,
      })),
    ),
    zones,
    requests: d.requests.map((r) => ({
      ...r,
      demand_id: r.shelter_id + "-" + item,
      item,
      version: 1,
      revision: 1,
      outstanding: r.requested - r.delivered,
    })),
    tasks: [],
    stock: d.collection_points.map((o) => ({
      ...o,
      item,
      version: 1,
      net_donations: o.available,
      reserved: 0,
      in_transit: 0,
      delivered: 0,
    })),
  };
  const comparison =
    item === "blanket"
      ? { ...bc, optimized: bo, fcfs: bf }
      : { ...jc, optimized: jo, fcfs: jf };
  return {
    b,
    comparison,
    tasks: [] as Load[],
    events: [] as Partial<Entry>[],
    draft: "",
  };
}
const cache = new Map<string, ReturnType<typeof initial>>();
// Only replay transitions are simulated. Edits that need a solver or an audited store are live-only.
function mock(s: Session, who: Role): Transport {
  return async (path, method, body) => {
    const key = s.run + s.item,
      item = s.item;
    if (!cache.has(key)) cache.set(key, initial(item));
    const state = cache.get(key)!,
      { b, comparison, tasks, events } = state;
    const c = body as Record<string, string | number>;
    const seq = b.snapshot_version;
    const current = tasks.find((t) => t.task_id === c?.task_id);
    const space =
      50 -
      tasks
        .filter(
          (t) =>
            t.owner_id === who &&
            [
              "CLAIMED",
              "IN_TRANSIT",
              "NEEDS_REVIEW",
              "RETURN_PENDING",
            ].includes(t.status),
        )
        .reduce((n, t) => n + t.quantity, 0);
    const result = () =>
      structuredClone({ ...comparison, sequence: seq, locked_tasks: tasks });
    if (method === "GET") {
      if (path === "/v1/board") return structuredClone(b);
      if (path.includes("/plans/compare")) return result();
      if (path === "/v1/tasks")
        return structuredClone({
          available_capacity: who === "dispatcher" ? null : space,
          tasks: tasks.filter(
            (t) =>
              who === "dispatcher" ||
              t.owner_id === who ||
              (t.status === "OPEN" && t.origin_id === "O1"),
          ),
        });
      if (path === "/v1/ledger") return structuredClone(events);
      if (path === "/v1/reconcile")
        return {
          sequence: seq,
          ok: b.stock.every(
            (x) =>
              x.net_donations ===
              x.available + x.reserved + x.in_transit + x.delivered,
          ),
          problems: [],
        };
      throw Error("Unavailable in frozen replay");
    }
    const record = (quantity: number) => {
      b.snapshot_version++;
      events.push({
        action: path.slice(4),
        sequence: b.snapshot_version,
        actor: who,
        quantity,
        reason: String(c.reason),
        timestamp: b.as_of,
      });
    };
    if (path === "/v1/plans/preview") {
      if (tasks.length)
        throw Error(
          "Reset the demo to replay the frozen plan, or use LIVE for a new solve.",
        );
      state.draft = String(c.request_id);
      record(0);
      return {
        ...result(),
        draft: {
          plan_id: state.draft,
          version: 1,
          snapshot_version: b.snapshot_version,
          status: "DRAFT",
        },
      };
    }
    if (path === "/v1/plans/approve") {
      if (
        c.snapshot_version !== seq ||
        c.plan_id !== state.draft ||
        tasks.length
      )
        throw new Conflict(409, "Stale snapshot", { sequence: seq });
      for (const t of comparison.optimized.trips) {
        const stock = b.stock.find((x) => x.origin_id === t.origin_id)!,
          r = b.requests.find((x) => x.shelter_id === t.shelter_id)!;
        stock.available -= t.quantity;
        stock.reserved += t.quantity;
        r.committed += t.quantity;
        tasks.push({
          task_id: "demo-" + (tasks.length + 1),
          item,
          origin_id: t.origin_id,
          quantity: t.quantity,
          demand_id: r.demand_id,
          shelter_id: r.shelter_id,
          owner_id: null,
          parent_id: null,
          request_revision: 1,
          collected: false,
          committed: t.quantity,
          status: "OPEN",
          version: 1,
        });
      }
      record(comparison.optimized.metrics.planned);
    } else if (path === "/v1/requests/revise") {
      const r = b.requests.find((x) => x.shelter_id === c.shelter_id)!;
      r.requested = Number(c.requested_total);
      r.outstanding = r.requested - r.delivered;
      r.revision++;
      r.version++;
      let left = r.outstanding;
      for (const t of tasks
        .filter((x) => x.demand_id === r.demand_id && x.committed)
        .sort((a, b) => Number(b.collected) - Number(a.collected))) {
        t.committed = Math.min(left, t.quantity);
        left -= t.committed;
        t.version++;
        t.status = "NEEDS_REVIEW";
        if (!t.collected) {
          const p = b.stock.find((x) => x.origin_id === t.origin_id)!;
          p.available += t.quantity - t.committed;
          p.reserved -= t.quantity - t.committed;
          if (!t.committed) t.status = "VOIDED";
          else t.quantity = t.committed;
        }
      }
      r.committed = r.outstanding - left;
      record(r.requested);
    } else if (current) {
      const t = current,
        p = b.stock.find((x) => x.origin_id === t.origin_id)!,
        r = b.requests.find((x) => x.demand_id === t.demand_id)!,
        q = t.quantity;
      if (c.expected_version !== t.version)
        throw new Conflict(409, "Task already taken", { ...t });
      switch (path.split("/").pop()) {
        case "claim":
          if (t.status !== "OPEN" || q > space)
            throw new Conflict(409, "Claim refused", { ...t });
          t.owner_id = who;
          t.status = "CLAIMED";
          break;
        case "release":
          t.owner_id = null;
          t.status = "OPEN";
          break;
        case "pickup":
          t.status = "IN_TRANSIT";
          t.collected = true;
          p.reserved -= q;
          p.in_transit += q;
          break;
        case "handoff":
          t.status = "DELIVERED";
          p.in_transit -= q;
          p.delivered += q;
          r.delivered += q;
          r.outstanding -= q;
          r.committed -= q;
          t.committed = 0;
          break;
        case "return":
          t.status = "RETURN_PENDING";
          r.committed -= t.committed;
          t.committed = 0;
          break;
        case "confirm-return":
          p.in_transit -= q;
          p.available += q;
          t.status = "RETURNED";
          break;
        default:
          throw Error("Use LIVE for coordinator routing.");
      }
      t.version++;
      record(q);
    } else throw Error("Use LIVE to edit the frozen scenario.");
    return structuredClone({
      tasks: current ? [current] : tasks,
      sequence: b.snapshot_version,
      plans: [],
      requests: b.requests,
      stock: b.stock,
      request_id: c.request_id,
    });
  };
}
