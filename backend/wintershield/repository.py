"""Atomic unit of work. Domain writes are staged until the callback succeeds."""
from copy import deepcopy
from dataclasses import dataclass
from threading import Lock
from typing import Callable,Protocol


class Conflict(Exception):
    """Compare-and-swap failed or contention persisted."""


@dataclass
class Commit:
    event: dict
    response: dict
    fingerprint: str


class Transaction:
    def __init__(self,rows,sequence):
        self.base=rows
        self.sequence=sequence
        self.pending={}

    def get(self,key):
        return deepcopy(self.pending.get(key,self.base.get(key)))

    def put(self,key,value,expected_version):
        prior=self.base.get(key,{}).get("version",0)
        if type(expected_version) is not int or expected_version!=prior:
            raise Conflict(key)
        self.pending[key]={**deepcopy(value),"version":prior+1}

    def view(self):
        return deepcopy(self.base|self.pending)


class Repository(Protocol):
    def get(self,key:str)->dict|None: ...
    def snapshot(self)->tuple[int,dict]: ...
    def receipt(self,request_id:str)->dict|None: ...
    def ledger(self)->list[dict]: ...
    def audited_snapshot(self)->tuple[int,dict,list[dict]]: ...
    def transaction(self,request_id:str,operation:Callable[[Transaction],Commit])->dict: ...


def receipt_for(commit):
    return {"fingerprint":commit.fingerprint,"response":commit.response}


class InMemoryRepository:
    def __init__(self):
        self._lock=Lock()
        self._rows={}
        self._events=[]
        self._receipts={}

    def get(self,key):
        with self._lock:
            return deepcopy(self._rows.get(key))

    def snapshot(self):
        with self._lock:
            return len(self._events),deepcopy(self._rows)

    def receipt(self,request_id):
        with self._lock:
            return deepcopy(self._receipts.get(request_id))

    def ledger(self):
        with self._lock:
            return deepcopy(self._events)

    def audited_snapshot(self):
        with self._lock:
            return len(self._events),deepcopy(self._rows),deepcopy(self._events)

    def transaction(self,request_id,operation):
        with self._lock:
            if request_id in self._receipts:
                return deepcopy(self._receipts[request_id])
            tx=Transaction(deepcopy(self._rows),len(self._events))
            commit=operation(tx)
            receipt=deepcopy(receipt_for(commit))
            event=deepcopy(commit.event)
            self._rows.update(deepcopy(tx.pending))
            self._events.append(event)
            self._receipts[request_id]=receipt
            return deepcopy(receipt)
