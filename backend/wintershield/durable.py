"""The durable Delhi workspace. No user-controlled run keys or destructive resets."""
from datetime import UTC, datetime
from typing import Literal
from uuid import NAMESPACE_URL, uuid5

from .dispatch import Entry, COORD
from .dynamo import DynamoRepository
from .models import Command
from .repository import Commit, InMemoryRepository
from .service import Service, authorize, digest, require, version
from .state import verify
from .scoring import instant
from .weather import fetch
from .web import WebService
from scripts.seed_demo import seed


class ForecastChange(Command):
    source: Literal["open", "replay"]


def initialise(repo, item):
    """Make one conditional transaction. A competing first visit receives the same receipt."""
    if repo.get("CONFIG") is not None:
        return
    rid = str(uuid5(NAMESPACE_URL, "wintershield/initial/v1/" + item))

    def init(tx):
        require(tx.sequence == 0 and not tx.view(), "Incomplete workspace. Restore from backup.")
        # Run the original data through domain validation. Discard the demo-only FCFS draft.
        scratch = Service(InMemoryRepository())
        seed(scratch, item)
        for key, value in scratch.repo.snapshot()[1].items():
            if not key.startswith("P#"):
                tx.put(key, value, 0)
        verify(tx.view())
        quantity = sum(v["available"] for k, v in tx.view().items() if k.startswith("S#"))
        event = Entry(actor="bootstrap", role="coordinator", action="initialise",
                      reason="Initial simulated Delhi inventory, roster and requests",
                      timestamp=datetime.now(UTC), quantity=quantity, prior_version=0,
                      new_version=1, request_id=rid, task_id=None, sequence=1,
                      target="CONFIG", changes=tx.pending)
        return Commit(event.model_dump(mode="json"), {"sequence": 1}, "seed-v1-" + item)

    repo.transaction(rid, init)
    if not repo.get("CONFIG"):
        raise RuntimeError("Workspace configuration missing after initialization")


class DurableService(WebService):
    def __init__(self, client, table, item, *, namespace="main"):
        if item not in ("blanket", "jacket"):
            raise ValueError("Invalid item")
        repo = DynamoRepository(client, table, namespace + "#" + item)
        initialise(repo, item)
        super().__init__(repo, item)
        self.weather = repo.get("CONFIG").get("weather")
        self.last_report = self.base["scenario"]["as_of"]

    def clock(self):
        # Never backdate the board when a forecast refresh fails or a coordinator
        # selects the replay after a more recent request. Misaligned scores HOLD.
        return max(super().clock(), self.last_report, key=instant)

    def snapshot_for(self, rows, item):
        # Use the exact version read with the stock even if another coordinator refreshed.
        self.weather = rows["CONFIG"].get("weather")
        self.last_report = max([self.base["scenario"]["as_of"]] + [
            record["reported_at"] for key,record in rows.items() if key.startswith("D#")
        ], key=instant)
        return super().snapshot_for(rows, item)

    def change_forecast(self, actor, command):
        authorize(actor, COORD)
        rid = str(command.request_id)
        sig = digest([actor.model_dump(), "forecast", command.model_dump(mode="json")])
        cached = self.repo.receipt(rid)
        if not cached:
            data = fetch(self.base["scenario"]["shelters"]) if command.source == "open" else None

            def update(tx):
                row = tx.get("CONFIG")
                version(row, command.expected_version)
                row["weather"] = data
                row["reviews"] = {}
                tx.put("CONFIG", row, command.expected_version)
                verify(tx.view())
                event = Entry(actor=actor.user_id, role=actor.role, action="forecast",
                              timestamp=datetime.now(UTC), reason=command.reason, quantity=0,
                              prior_version=command.expected_version, new_version=command.expected_version+1,
                              request_id=rid, task_id=None, sequence=tx.sequence+1,
                              target="CONFIG", changes=tx.pending)
                return Commit(event.model_dump(mode="json"),
                              {"source": command.source, "sequence": tx.sequence+1}, sig)
            cached = self.repo.transaction(rid, update)
        require(cached["fingerprint"] == sig, "Request ID reused")
        return cached["response"]
