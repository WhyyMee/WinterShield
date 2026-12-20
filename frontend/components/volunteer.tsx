import teams from "../../config/teams.json";
import { useState } from "react";
import {
  MapPin,
  ArrowRight,
  Hand,
  Truck,
  HeartHandshake,
  RotateCcw,
  PackageOpen,
} from "lucide-react";
import {
  command,
  names,
  fixtures,
  people,
  type Role,
  type API,
  type Session,
} from "../lib/api";
import type { Load, TaskList } from "../lib/generated";
import { Button } from "./ui/button";
import { Sheet } from "./ui/sheet";
import { TaskStatus, ErrorBox, Count } from "./common";
type Props = {
  a: API;
  s: Session;
  t: TaskList;
  who: Role;
  refresh: () => Promise<void>;
};
export function Volunteer({ a, s, t, who, refresh }: Props) {
  const [id, open] = useState(""),
    [err, error] = useState<unknown>(),
    [pending, set] = useState(false),
    [info, notify] = useState("");
  const q = t.available_capacity ?? 0,
    cap = fixtures[s.item].scenario.volunteers.find(
      (v) => v.volunteer_id === who,
    )!.capacity;
  const team = teams.find((t) => t.volunteers.includes(who));
  const home = (x: Load) => !!team?.shelters.includes(x.shelter_id);
  const active = t.tasks.find((x) => x.task_id === id);
  async function act(
    x: Load,
    action: "claim" | "pickup" | "handoff" | "release" | "return",
  ) {
    set(true);
    error(null);
    notify("");
    try {
      const body = {
        ...command(x.version, "Volunteer " + action),
        task_id: x.task_id,
      };
      const result =
        action === "handoff"
          ? await a("/v1/tasks/handoff", {
              ...body,
              accepted: x.quantity,
              request_revision: x.request_revision,
            })
          : await a(
              ("/v1/tasks/" + action) as
                | "/v1/tasks/claim"
                | "/v1/tasks/pickup"
                | "/v1/tasks/return"
                | "/v1/tasks/release",
              body,
            );
      notify(
        x.shelter_id +
          " · " +
          (action === "handoff"
            ? "Handoff confirmed · " + x.quantity
            : result.tasks[0].status.replaceAll("_", " ")),
      );
      open("");
    } catch (e) {
      open("");
      error(e);
    } finally {
      await refresh();
      set(false);
    }
  }
  function buttons(x: Load) {
    const over = x.status === "OPEN" && x.quantity > q;
    return (
      <>
        {x.status === "OPEN" ? (
          <>
            <Button disabled={pending || over} onClick={() => act(x, "claim")}>
              <Hand />
              Claim
            </Button>
            {over && (
              <p>
                Over capacity · {x.quantity} required, {q} remaining.
              </p>
            )}
          </>
        ) : x.status === "CLAIMED" ? (
          <>
            <Button disabled={pending} onClick={() => act(x, "pickup")}>
              <PackageOpen />
              Confirm pickup
            </Button>
            <Button
              variant="outline"
              disabled={pending}
              onClick={() => act(x, "release")}
            >
              Release
            </Button>
          </>
        ) : x.status === "IN_TRANSIT" ? (
          <Button disabled={pending} onClick={() => act(x, "handoff")}>
            <HeartHandshake />
            Confirm handoff
          </Button>
        ) : x.status === "NEEDS_REVIEW" ? (
          <p>Wait for coordinator approval before handoff.</p>
        ) : null}
        {(x.status === "IN_TRANSIT" || x.status === "NEEDS_REVIEW") &&
          x.collected && (
            <Button
              variant="outline"
              disabled={pending}
              onClick={() => act(x, "return")}
            >
              <RotateCcw />
              Return
            </Button>
          )}
      </>
    );
  }
  return (
    <div className="stack volunteer">
      <section className="panel row spread">
        <div>
          <p>{people[who] ?? "Volunteer · " + who}</p>
          <h1>My tasks</h1>
          <p>
            {team
              ? team.area + " · " + team.username
              : "Delhi · Citywide relief pool"}
          </p>
          {team && (
            <p className="small">
              Partner · {team.volunteers.find((v) => v !== who)} · Home shelters{" "}
              {team.shelters.join(" and ")}
            </p>
          )}
          <p>
            {q} of {cap} carrying slots free
          </p>
        </div>
        <div className="ring">
          <svg viewBox="0 0 42 42" aria-hidden>
            <circle cx="21" cy="21" r="17" />
            <circle
              cx="21"
              cy="21"
              r="17"
              pathLength="100"
              strokeDasharray={(q / cap) * 100 + " 100"}
            />
          </svg>
          <Count n={q} />
        </div>
      </section>
      <ErrorBox error={err} />
      {info && (
        <div
          role="status"
          className={"notice " + (info.includes("Handoff") ? "warm" : "")}
        >
          <Truck />
          {info}
        </div>
      )}
      {!t.tasks.length && (
        <p className="panel">
          No eligible loads. A coordinator must approve a plan first.
        </p>
      )}
      {[...t.tasks]
        .sort(
          (x, y) =>
            Number(x.status === "OPEN") - Number(y.status === "OPEN") ||
            Number(home(y)) - Number(home(x)),
        )
        .map((x) => (
          <section key={x.task_id} className="panel stack">
            <div className="row spread">
              <h2>
                {x.quantity} {s.item}s
              </h2>
              <TaskStatus t={x} />
              {home(x) && (
                <span className="tag">
                  <MapPin />
                  Home area
                </span>
              )}
            </div>
            <p className="row">
              <PackageOpen />
              {names(s.item, x.origin_id)}
            </p>
            <p className="row">
              <MapPin />
              {x.shelter_id} · {names(s.item, x.shelter_id)}
            </p>
            <button className="link" onClick={() => open(x.task_id)}>
              Task details
              <ArrowRight />
            </button>
            {buttons(x)}
          </section>
        ))}
      {active && (
        <Sheet bottom title="Task details" close={() => open("")}>
          <div className="stack">
            <TaskStatus t={active} />
            <h3>
              {active.quantity} {s.item}s
            </h3>
            <p>Pickup · {names(s.item, active.origin_id)}</p>
            <p>Deliver · {names(s.item, active.shelter_id)}</p>
            <p>
              Request revision {active.request_revision} · load v
              {active.version}
            </p>
            {buttons(active)}
          </div>
        </Sheet>
      )}
    </div>
  );
}
