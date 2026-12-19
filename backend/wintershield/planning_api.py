"""Coordinator-only comparison and draft API."""

from fastapi import Depends

from . import dispatch as d
from . import models as m
from .replanning import evaluate, preview
from .service import Error


class Comparison(m.Model):
    snapshot_id: str
    input_sha256: str
    item: m.Item
    as_of: str
    simulated: bool
    source: str | None
    disclaimer: str
    sequence: m.Count
    fcfs: dict
    optimized: dict
    comparison: dict | None
    shelters: list[dict]
    S02: dict | None
    affected: list[dict]
    locked_tasks: list[d.Load]
    reopened: list[dict]
    voided: list[d.Load]
    draft: d.Dispatch | None = None


def mount(api, service, identity, options, seconds):
    auth = Depends(identity)

    @api.get(
        "/v1/plans/compare", operation_id="comparePlans", **options(d.COORD, Comparison)
    )
    def compare(item: m.Item, actor=auth):
        """Read the current comparison and sequence. No stock or draft changes."""
        try:
            return evaluate(service, actor, item, seconds=seconds)[1]
        except ValueError as exc:
            raise Error(422, str(exc)) from exc

    @api.post(
        "/v1/plans/preview",
        operation_id="previewPlans",
        **options(d.COORD, Comparison, "ledger sequence"),
    )
    def propose(payload: m.Preview, actor=auth):
        """Create a proposed draft only. Use its versions for separate coordinator approval."""
        try:
            return preview(service, actor, payload, seconds=seconds)
        except ValueError as exc:
            raise Error(422, str(exc)) from exc
