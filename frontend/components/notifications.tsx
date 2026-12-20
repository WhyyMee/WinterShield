import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import {
  Check,
  Bell,
  Clock3,
  ArrowUpRight,
  RefreshCw,
  X,
  Radio,
  CircleOff,
  UsersRound,
  MapPin,
} from "lucide-react";
import { names, time } from "../lib/api";
import { intake, IntakeError } from "../lib/intake";
import type { Decision, Notice } from "../lib/intake.generated";
import { Button } from "./ui/button";
import { Sheet } from "./ui/sheet";
import { ErrorBox } from "./common";

export function useInbox(enabled: boolean, visible: boolean) {
  return useQuery({
    enabled,
    queryKey: ["ngo-inbox"],
    queryFn: () => intake("/v1/notifications"),
    refetchInterval: visible ? 10000 : 30000,
    refetchOnWindowFocus: true,
  });
}

function summary(r: Notice) {
  return [
    r.blanket && r.blanket + " blankets",
    r.jacket && r.jacket + " jackets",
  ]
    .filter(Boolean)
    .join(" · ");
}
export function Notifications({
  clearPlan,
  inbox,
}: {
  clearPlan: () => void;
  inbox: ReturnType<typeof useInbox>;
}) {
  const [id, select] = useState("");
  const [message, notify] = useState("");
  const [working, setWorking] = useState(false);
  const [failure, showError] = useState<unknown>();
  const client = useQueryClient();
  const me = inbox.data?.teams.find((t) => t.username === inbox.data.viewer);
  const [switching, setSwitching] = useState(false);
  const [dutyError, setDutyError] = useState<unknown>();
  async function changeDuty() {
    if (!me || switching) return;
    setSwitching(true);
    setDutyError(null);
    notify("");
    try {
      await intake("/v1/notifications/duty", {
        request_id: crypto.randomUUID(),
        expected_version: me.version,
        available: !me.available,
      });
      notify(
        me.available
          ? "Shift ended. Pending requests will move to the nearest available team or wait in the queue."
          : "Shift started. Your inbox now covers the closest pending requests.",
      );
    } catch (e) {
      setDutyError(e);
    } finally {
      await inbox.refetch();
      setSwitching(false);
    }
  }
  const review = useQuery({
    queryKey: ["ngo-review", id],
    enabled: !!id,
    gcTime: 0,
    staleTime: 0,
    refetchOnWindowFocus: false,
    queryFn: () =>
      intake("/v1/notifications/{notification_id}", { notification_id: id }),
  });
  function choose(key: string) {
    showError(null);
    select(key);
    if (key) notify("");
  }
  async function decide(decision: Decision["decision"]) {
    const view = review.data;
    if (!view || working) return;
    setWorking(true);
    showError(null);
    try {
      const out = await intake("/v1/notifications/decision", {
        notification_id: id,
        request_id: crypto.randomUUID(),
        decision,
        expected_version: view.notice.version,
        demand_versions: Object.fromEntries(
          view.changes.map((c) => [c.item, c.version]),
        ),
      });
      select("");
      if (out.status === "accepted") {
        clearPlan();
        notify(
          "Accepted · " +
            view.notice.shelter_id +
            " · " +
            out.changes
              .map(
                (c) =>
                  c.item +
                  "s requested " +
                  c.requested +
                  " → " +
                  (c.requested + c.additional),
              )
              .join(" · ") +
            ". Stock unchanged.",
        );
        await Promise.all(
          ["run", "ledger", "map"].map((key) =>
            client.invalidateQueries({ queryKey: [key] }),
          ),
        );
      } else
        notify(
          "Rejected · " + view.notice.organization + ". Demand unchanged.",
        );
    } catch (error) {
      showError(
        error instanceof IntakeError && error.status === 409
          ? new Error(
              "The request or demand changed. Close this review and reopen it for the latest values.",
            )
          : error,
      );
    } finally {
      setWorking(false);
      await inbox.refetch();
    }
  }
  const detail = review.data;
  const reassigned =
    !!id &&
    !!inbox.data &&
    !inbox.data.pending.some((r) => r.notification_id === id);
  return (
    <section className="stack ngo-list">
      {me && (
        <div className="team-strip">
          <div>
            <p className="row area-label">
              {me.available ? <Radio /> : <CircleOff />}
              {me.available
                ? "On duty until " + time(me.until)
                : "Off duty"} · {me.username}
            </p>
            <h2>{me.area} Delhi</h2>
            <p>{me.shelters.map((s) => names("blanket", s)).join(" · ")}</p>
            <p className="row">
              <UsersRound /> Your volunteers · {me.volunteers.join(" and ")}
            </p>
          </div>
          <div>
            <Button
              onClick={changeDuty}
              disabled={switching}
              variant={me.available ? "outline" : "default"}
            >
              {me.available ? <CircleOff /> : <Radio />}
              {switching
                ? "Updating…"
                : me.available
                  ? "End shift"
                  : "Start 8-hour shift"}
            </Button>
            <p className="small">Only on-duty coordinators receive requests.</p>
          </div>
        </div>
      )}
      <ErrorBox error={dutyError} />
      {!!inbox.data?.queued && (
        <p className="notice" role="status">
          <Clock3 />
          {inbox.data.queued} waiting for a coordinator. Start a shift to
          receive requests.
        </p>
      )}
      {inbox.data && (
        <details className="area-roster">
          <summary>
            Coverage · {inbox.data.teams.filter((t) => t.available).length} of{" "}
            {inbox.data.teams.length} areas on duty
          </summary>
          <p>
            Each pending request goes to the closest on-duty base by
            straight-line distance. Changing shifts can reassign open requests.
          </p>
          {inbox.data.teams.map((t) => (
            <div className="duty-row" key={t.username}>
              <b>
                {t.area} · {t.username}
              </b>
              <span>
                {t.shelters.join(" / ")} · {t.volunteers.join(" + ")}
              </span>
              <span className="row">
                {t.available ? <Radio /> : <CircleOff />}
                {t.available ? "On duty" : "Off duty"}
              </span>
            </div>
          ))}
        </details>
      )}
      <div className="row spread">
        <h2 className="row">
          <Bell /> Pending requests · {inbox.data?.pending.length ?? "…"}
        </h2>
        <Button
          variant="outline"
          disabled={inbox.isFetching}
          onClick={() => inbox.refetch()}
        >
          <RefreshCw /> Refresh
        </Button>
      </div>
      <p>
        Verify the NGO and check for duplicate requests before adding units to
        shelter demand.
      </p>
      <div role="status" aria-live="polite">
        {message}
      </div>
      <ErrorBox error={inbox.error} />
      {inbox.isPending && <p role="status">Checking requests…</p>}
      {inbox.data?.pending.length === 0 && (
        <p className="panel">No pending requests.</p>
      )}
      {inbox.data?.pending.map((r) => (
        <div className="ngo-entry" key={r.notification_id}>
          <div>
            <p className="row small">
              <Clock3 size={16} />
              Pending · {time(r.submitted_at)}
            </p>
            <h3>{r.organization}</h3>
            <p>
              {r.shelter_id} · {names("blanket", r.shelter_id)}
            </p>
            <small>Ref {r.notification_id.slice(0, 8)}</small>
            {r.distance_m != null && (
              <p className="row small">
                <MapPin />
                {(r.distance_m / 1000).toFixed(2)} km from your base · nearest
                on duty
              </p>
            )}
          </div>
          <strong>{summary(r)}</strong>
          <Button onClick={() => choose(r.notification_id)}>
            Review <ArrowUpRight />
          </Button>
        </div>
      ))}
      {!!inbox.data?.recent.length && (
        <>
          <h2>Recently reviewed</h2>
          {inbox.data.recent.map((r) => (
            <div key={r.notification_id} className="ngo-entry">
              <div>
                <strong>{r.organization}</strong>
                <p>
                  {r.shelter_id} · {time(r.decided_at ?? null)} ·{" "}
                  {r.notification_id.slice(0, 8)}
                </p>
              </div>
              <p>{summary(r)}</p>
              <strong className="row">
                {r.status === "accepted" ? <Check /> : <X />}
                {r.status === "accepted" ? "Accepted" : "Rejected"}
              </strong>
            </div>
          ))}
        </>
      )}
      {id && (
        <Sheet
          title="Review request"
          close={() => {
            if (!working) choose("");
          }}
        >
          <div className="stack ngo-review">
            {review.isPending && <p role="status">Checking current demand…</p>}
            <ErrorBox error={review.error} />
            {reassigned && (
              <p role="alert">
                This request was reassigned or reviewed. Close this sheet and
                refresh.
              </p>
            )}
            {detail && !reassigned && (
              <>
                <div>
                  <p className="small">NGO · Self-reported</p>
                  <h3>{detail.notice.organization}</h3>
                  <p>{detail.contact}</p>
                  <p>Ref {id}</p>
                </div>
                <strong>
                  {detail.notice.shelter_id} ·{" "}
                  {names("blanket", detail.notice.shelter_id)}
                </strong>
                {detail.changes.map((c) => (
                  <div key={c.item} className="inset stack">
                    <h3>
                      +{c.additional} {c.item}s
                    </h3>
                    <p>
                      Requested · {c.requested} → {c.requested + c.additional}
                    </p>
                    <p>
                      Outstanding · {c.outstanding} →{" "}
                      {c.outstanding + c.additional}
                    </p>
                    {!!c.reviewing && (
                      <p role="status">
                        {c.reviewing} active tasks will need review before
                        handoff.
                      </p>
                    )}
                  </div>
                ))}
                <p>
                  Accept adds these units to demand. Stock and confirmed
                  deliveries stay unchanged. Generate a fresh plan after
                  accepting.
                </p>
                <ErrorBox error={failure} />
                <div className="row">
                  <Button
                    disabled={working || !!failure}
                    onClick={() => decide("accept")}
                  >
                    <Check /> Accept
                  </Button>
                  <Button
                    disabled={working || !!failure}
                    variant="outline"
                    onClick={() => decide("reject")}
                  >
                    <X /> Reject
                  </Button>
                </div>
                {working && <p role="status">Recording decision…</p>}
              </>
            )}
          </div>
        </Sheet>
      )}
    </section>
  );
}
