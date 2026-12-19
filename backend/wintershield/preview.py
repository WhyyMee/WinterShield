"""Inspectable contract. Only health and docs succeed until implementation."""

import secrets
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from . import models as m

C = ("coordinator",)
V = ("volunteer",)
BOTH = C + V
bearer = HTTPBearer(
    scheme_name="AccessToken",
    bearerFormat="JWT",
    auto_error=False,
    description="Target is a Cognito access token. Local preview accepts only temporary keys printed at startup.",
)


def create_app(local_keys: dict[str, m.Role] | None = None) -> FastAPI:
    keys = dict(local_keys or {})
    app = FastAPI(
        title="WinterShield · Delhi winter relief",
        version="0.1.0",
        description=(
            "Phase 0 contract preview. Simulated data. Planning only. No validated medical or emergency use. "
            "Protected routes check a temporary local role and request shape, then return 501. "
            "Success and conflict schemas describe the planned API. All timestamps require a UTC offset. "
            "A 409 requires a refresh before issuing a new command. An identical retry uses the original request_id."
        ),
    )

    @app.get(
        "/health", response_model=m.Health, tags=["Preview"], operation_id="health"
    )
    def health():
        return m.Health(phase="contract", writes_enabled=False)

    def options(roles, tag, operation, summary, description, model):
        def authorize(
            credentials: Annotated[
                HTTPAuthorizationCredentials | None, Security(bearer)
            ],
        ):
            role = keys.get(credentials.credentials) if credentials else None
            if role is None:
                raise HTTPException(
                    401,
                    "Missing or invalid access token",
                    headers={"WWW-Authenticate": "Bearer"},
                )
            if role not in roles:
                raise HTTPException(403, "Role denied")

        return {
            "tags": [tag],
            "operation_id": operation,
            "summary": summary,
            "description": description,
            "dependencies": [Depends(authorize)],
            "response_model": model,
            "openapi_extra": {"x-roles": list(roles)},
            "responses": {
                401: {"model": m.Problem, "description": "Authentication required"},
                403: {"model": m.Problem, "description": "Role or ownership denied"},
                404: {"model": m.Problem, "description": "Unknown resource"},
                501: {
                    "model": m.Problem,
                    "description": "Contract preview only. No business state exists.",
                },
            },
        }

    def unavailable():
        raise HTTPException(501, "Phase 0 contract only. No operation was executed.")

    app.get(
        "/v1/board",
        **options(
            C,
            "Coordination",
            "board",
            "Read one consistent planning snapshot",
            "Use the same points, routes, risk and need records for the map and fallback list.",
            m.Board,
        ),
    )(unavailable)
    app.get(
        "/v1/tasks",
        **options(
            V,
            "Volunteer",
            "pickups",
            "List suitable open tasks and my assignments",
            "Includes remaining capacity. Other volunteers' assignments are excluded.",
            m.Pickups,
        ),
    )(unavailable)

    @app.get(
        "/v1/tasks/{task_id}",
        **options(
            BOTH,
            "Volunteer",
            "task",
            "Check current destination and status",
            "Coordinator, owner or eligible volunteer viewing an open task.",
            m.Task,
        ),
    )
    def task(task_id: m.Id):
        unavailable()

    @app.get(
        "/v1/plans/{plan_id}",
        **options(
            C,
            "Planning",
            "plan",
            "Read saved comparison",
            "Both outcomes refer to the same immutable snapshot.",
            m.Plan,
        ),
    )
    def plan(plan_id: m.Id):
        unavailable()

    @app.get(
        "/v1/events/{request_id}",
        **options(
            C,
            "Coordination",
            "events",
            "Inspect an audited command",
            "Returns the changes committed in one transaction.",
            list[m.Event],
        ),
    )
    def events(request_id: m.UUID):
        unavailable()

    def write(
        path,
        roles,
        tag,
        operation,
        summary,
        target,
        command,
        description,
        result=m.Change,
    ):
        def submit(payload: command):
            unavailable()

        opts = options(
            roles,
            tag,
            operation,
            summary,
            f"expected_version targets {target}. {description}",
            result,
        )
        opts["openapi_extra"]["x-version-target"] = target
        opts["responses"][409] = {
            "model": m.Conflict,
            "description": "Conflict. Claim loser receives the current task with private owner details redacted.",
        }
        if command is m.Preview:
            opts["responses"][503] = {
                "model": m.Problem,
                "description": "No feasible solution before timeout. Keep approved plan and retry.",
            }
        app.post("/v1/" + path, **opts)(submit)

    write(
        "stock/adjust",
        C,
        "Coordination",
        "adjustStock",
        "Record a donation or correct free stock",
        "origin and item",
        m.AdjustStock,
        "Removal may consume only available units. A new row starts with an addition.",
    )
    write(
        "requests/revise",
        C,
        "Coordination",
        "reviseRequest",
        "Create, revise or cancel demand",
        "shelter and item",
        m.ReviseRequest,
        "Reject totals below delivered. Cancel excess reservations and flag affected tasks, including collected units.",
    )
    write(
        "zones/vulnerability",
        C,
        "Coordination",
        "setVulnerability",
        "Set aggregate support fraction",
        "zone",
        m.SetVulnerability,
        "Store only a fraction between zero and one.",
    )
    write(
        "zones/review",
        C,
        "Coordination",
        "reviewPriority",
        "Document a time-limited manual priority",
        "zone",
        m.ReviewPriority,
        "Retain missing-input warnings. A new input invalidates this decision.",
    )
    write(
        "plans/preview",
        C,
        "Planning",
        "preview",
        "Compare FCFS and optimized proposals",
        "board snapshot",
        m.Preview,
        "Save a draft with the frozen inputs and two outcomes. Hold unresolved zones. No reservations.",
        m.Plan,
    )
    write(
        "plans/approve",
        C,
        "Planning",
        "approve",
        "Approve the optimized draft once",
        "plan",
        m.Approve,
        "Also match the stored and current snapshot versions and validity window. Reserve and create open tasks atomically.",
    )
    write(
        "tasks/void",
        C,
        "Coordination",
        "void",
        "Void an uncollected reservation",
        "task",
        m.TaskCommand,
        "Release any claimed capacity and return reserved units to available.",
    )
    write(
        "tasks/resolve",
        C,
        "Coordination",
        "resolve",
        "Approve the current or a replacement destination",
        "task",
        m.ResolveLoad,
        "Check destination version, item, need and route. Split any held surplus without releasing physical custody. A reserved task may only be reconfirmed at its original destination.",
    )
    write(
        "tasks/confirm-return",
        C,
        "Coordination",
        "confirmReturn",
        "Confirm physical receipt at the origin",
        "task",
        m.ConfirmReturn,
        "Require the original point and exact pending quantity. Restore stock and capacity once.",
    )
    for action, desc in (
        (
            "claim",
            "Only an eligible open task that fits remaining capacity. Reserve capacity atomically.",
        ),
        (
            "release",
            "Owner only before collection. Reopen the task and release capacity while keeping stock reserved.",
        ),
        (
            "pickup",
            "Owner only on an up-to-date claim. Move the full quantity from reserved to in transit.",
        ),
        (
            "return",
            "Owner only with a collected load. Mark return pending. Keep stock in transit and capacity occupied.",
        ),
    ):
        write(
            "tasks/" + action,
            V,
            "Volunteer",
            action,
            action.capitalize() + " a task",
            "task",
            m.TaskCommand,
            desc,
        )
    write(
        "tasks/handoff",
        V,
        "Volunteer",
        "handoff",
        "Confirm accepted units",
        "task",
        m.Handoff,
        "Owner only after pickup. Check current demand revision and approved destination. Keep any unaccepted remainder in transit on hold.",
    )
    return app


# Importing the app without a preview session denies every protected call.
app = create_app()


def serve():
    import uvicorn

    keys = {secrets.token_urlsafe(32): role for role in BOTH}
    print(
        "Local preview only. Paste one temporary key into /docs → Authorize.",
        flush=True,
    )
    for key, role in keys.items():
        print(role, key, flush=True)
    uvicorn.run(create_app(keys), host="127.0.0.1", port=8000)


if __name__ == "__main__":
    serve()
