"""Inventory service. All command paths, including scripts, use the same transaction."""
from copy import deepcopy
from datetime import datetime,timezone
from uuid import uuid4
from hashlib import sha256
import json

from pydantic import ValidationError
from .auth import Actor
from .dispatch import COMMANDS,READS,Result,Entry
from .repository import Repository,Commit,Conflict
from .state import TRANSITIONS,occupied,stock_id,verify,replay


class Error(Exception):
    def __init__(self,status,detail,current=None):
        super().__init__(detail)
        self.status=status
        self.body={"detail":detail,"current":deepcopy(current)}


def require(condition,detail,current=None,code=409):
    if not condition:
        raise Error(code,detail,current)


def authorize(actor,roles):
    require(isinstance(actor,Actor) and actor.role in roles,"Forbidden",code=403)


def fetch(rows,key):
    require(key in rows,"Resource not found",code=404)
    return rows[key]


def version(row,expected):
    require((row or {}).get("version",0)==expected,"Stale version",row)


def digest(value):
    return sha256(json.dumps(value,sort_keys=True,separators=(",",":")).encode()).hexdigest()


def demand_id(shelter,item):
    name=shelter+"-"+item
    return name if len(name)<=64 else digest([shelter,item])


def move(t,action,status):
    sources,targets=TRANSITIONS[action]
    require((t.get("status") in sources if sources else "status" not in t) and status in targets,
        "Illegal task transition",t)
    t["status"]=status


def group(rows,prefix):
    return [rows[k] for k in sorted(rows) if k.startswith(prefix+"#")]


def route(rows,origin,shelter):
    routes=rows.get("CONFIG",{}).get("routes")
    require(routes is None or shelter in routes.get(origin,[]),"Unreachable destination")


def child(rows,t,quantity,status):
    split={**t,"task_id":uuid4().hex,"parent_id":t["task_id"],"quantity":quantity,"committed":0}
    split.pop("version",None)
    split.pop("status")
    if status=="VOIDED":
        split["owner_id"]=None
    move(split,"split",status)
    rows["T#"+split["task_id"]]=split
    return split


def release_stock(rows,t,q):
    stock=rows[stock_id(t["origin_id"],t["item"])]
    stock["reserved"]-=q
    stock["available"]+=q


def revise(rows,c):
    did=demand_id(c.shelter_id,c.item)
    key="D#"+did
    current=rows.get(key)
    version(current,c.expected_version)
    old=current or {"delivered":0,"revision":0}
    require(c.requested>=old["delivered"],"Below confirmed deliveries",current)
    require(old.get("zone_id",c.zone_id)==c.zone_id,"Cannot change shelter zone",current)
    remaining=c.requested-old["delivered"]
    rows[key]={**old,"demand_id":did,"shelter_id":c.shelter_id,"zone_id":c.zone_id,
        "item":c.item,"requested":c.requested,"delivered":old["delivered"],"outstanding":remaining,
        "reported_at":c.reported_at.isoformat(),"revision":old["revision"]+1,"committed":0}
    affected=[t for t in group(rows,"T") if t["demand_id"]==did and t["status"] in TRANSITIONS["revise"][0]]
    for t in sorted(affected,key=lambda x:(not x["collected"],x["owner_id"] is None,x["task_id"])):
        q=t["quantity"]
        keep=min(remaining,q)
        remaining-=keep
        t["committed"]=keep
        if not t["collected"] and keep<q:
            release_stock(rows,t,q-keep)
            if not keep:
                t["owner_id"]=None
                move(t,"revise","VOIDED")
                continue
            child(rows,t,q-keep,"VOIDED")
            t["quantity"]=keep
        move(t,"revise","NEEDS_REVIEW")
    return key,c.requested


def plan(rows,c,action,sequence):
    key="P#"+c.plan_id
    plan=rows.get(key)
    version(plan,c.expected_version)
    if action=="draft":
        require(plan is None,"Plan already exists",plan)
        plan={"plan_id":c.plan_id,"status":"DRAFT","snapshot_version":sequence+1,
            "lines":[line.model_dump() for line in c.lines],"stock_versions":{},
            "demand_revisions":{},"demand_versions":{}}
        rows[key]=plan
    else:
        require(plan is not None and plan["status"]=="DRAFT","Draft required",plan)
        for k,v in plan["stock_versions"].items():
            version(rows[k],v)
        for did,v in plan["demand_versions"].items():
            d=rows["D#"+did]
            require(d["revision"]==plan["demand_revisions"][did],"Demand changed",d)
            version(d,v)
        require(plan["snapshot_version"]==c.snapshot_version==sequence,"Stale snapshot",
                {"sequence":sequence,"plan":plan})
    total=0
    available={}
    need={}
    for line in plan["lines"]:
        did,oid,q=line["demand_id"],line["origin_id"],line["quantity"]
        d=fetch(rows,"D#"+did)
        sk=stock_id(oid,d["item"])
        s=fetch(rows,sk)
        route(rows,oid,d["shelter_id"])
        available.setdefault(sk,s["available"])
        need.setdefault(did,d["outstanding"]-d["committed"])
        require(q<=available[sk],"Insufficient stock",s)
        require(q<=need[did],"Insufficient open need",d)
        available[sk]-=q
        need[did]-=q
        total+=q
        if action=="draft":
            plan["stock_versions"][sk]=s["version"]
            plan["demand_revisions"][did]=d["revision"]
            plan["demand_versions"][did]=d["version"]
        else:
            s["available"]-=q
            s["reserved"]+=q
            t={**line,"task_id":uuid4().hex,"shelter_id":d["shelter_id"],"item":d["item"],
                "request_revision":d["revision"],"committed":q,"collected":False,
                "owner_id":None,"parent_id":None}
            move(t,"approve","OPEN")
            rows["T#"+t["task_id"]]=t
    if action!="draft":
        plan["status"]="APPROVED"
    return key,total


def task_action(rows,actor,c,op):
    key="T#"+c.task_id
    t=fetch(rows,key)
    if actor.role=="volunteer" and op!="claim":
        require(t["owner_id"]==actor.user_id,"Only the owner may act",code=403)
    if op=="claim" and t["status"]!="OPEN":
        raise Error(409,"Task already taken",{**t,"owner_id":None})
    version(t,c.expected_version)
    require(t["status"] in TRANSITIONS[op][0],"Illegal task transition",t)
    q=t["quantity"]
    s=rows[stock_id(t["origin_id"],t["item"])]
    d=rows["D#"+t["demand_id"]]
    if op=="claim":
        profile=rows.get("CONFIG",{}).get("volunteers",{}).get(actor.user_id)
        require(profile is not None and profile["origin_id"] in (None,t["origin_id"]),"Ineligible volunteer",code=403)
        require(q<=profile["capacity"]-occupied(rows,actor.user_id),"Capacity exceeded",t)
        move(t,op,"CLAIMED")
        t["owner_id"]=actor.user_id
    elif op=="release":
        move(t,op,"OPEN")
        t["owner_id"]=None
    elif op=="pickup":
        require(t["request_revision"]==d["revision"],"Outdated demand",t)
        move(t,op,"IN_TRANSIT")
        t["collected"]=True
        s["reserved"]-=q
        s["in_transit"]+=q
    elif op=="void":
        require(not t["collected"],"Physical return required",t)
        move(t,op,"VOIDED")
        release_stock(rows,t,q)
        t.update(owner_id=None,committed=0)
    elif op=="return":
        require(t["collected"],"Pickup required",t)
        move(t,op,"RETURN_PENDING")
        t["committed"]=0
    elif op=="confirm-return":
        require(t["origin_id"]==c.origin_id and c.received==q,"Origin or count does not match",t)
        move(t,op,"RETURNED")
        s["in_transit"]-=q
        s["available"]+=q
    elif op=="resolve":
        dest=fetch(rows,"D#"+c.destination_request_id)
        version(dest,c.destination_version)
        same=dest["demand_id"]==t["demand_id"]
        require(t["collected"] or (same and c.quantity==q),"Reconfirm uncollected load in full or void",t)
        require(dest["item"]==t["item"],"Different item",dest)
        route(rows,t["origin_id"],dest["shelter_id"])
        free=dest["outstanding"]-dest["committed"]+(t["committed"] if same else 0)
        require(c.quantity<=q and c.quantity<=free,"Exceeds load or current need",dest)
        if c.quantity<q:
            child(rows,t,q-c.quantity,"NEEDS_REVIEW")
        q=c.quantity
        move(t,op,"IN_TRANSIT" if t["collected"] else ("CLAIMED" if t["owner_id"] else "OPEN"))
        t.update(quantity=q,committed=q,demand_id=dest["demand_id"],shelter_id=dest["shelter_id"],
            request_revision=dest["revision"])
    elif op=="handoff":
        require(c.request_revision==t["request_revision"]==d["revision"],"Stale request revision",d)
        require(c.accepted<=min(q,d["outstanding"]),"Invalid acceptance",t)
        if c.accepted<q:
            child(rows,t,q-c.accepted,"NEEDS_REVIEW")
        q=c.accepted
        move(t,op,"DELIVERED")
        t.update(quantity=q,committed=0)
        s["in_transit"]-=q
        s["delivered"]+=q
        d["delivered"]+=q
        d["outstanding"]-=q
    return key,q


def apply(rows,actor,action,c,sequence):
    if action=="setup":
        require(not rows and c.expected_version==0,"Only an empty run can be initialized")
        rows["CONFIG"]=c.model_dump(mode="json",include={"volunteers","routes"})
        return "CONFIG",0
    if action=="stock/adjust":
        key=stock_id(c.origin_id,c.item)
        s=rows.get(key)
        version(s,c.expected_version)
        if s is None:
            s=rows[key]=dict(origin_id=c.origin_id,item=c.item,net_donations=0,available=0,
                reserved=0,in_transit=0,delivered=0)
        delta=c.quantity if c.direction=="add" else -c.quantity
        require(s["available"]+delta>=0,"Cannot remove committed stock",s)
        s["net_donations"]+=delta
        s["available"]+=delta
        return key,c.quantity
    if action=="requests/revise":
        return revise(rows,c)
    if action in ("draft","plans/approve"):
        return plan(rows,c,action,sequence)
    return task_action(rows,actor,c,action.split("/")[1])


def stage_command(tx, actor, action, c, signature):
    """Validate and stage one domain command for an authorized transaction."""
    authorize(actor, COMMANDS[action][0])
    before=tx.view()
    rows=deepcopy(before)
    target,quantity=apply(rows,actor,action,c,tx.sequence)
    tasks=group(rows,"T")
    for demand in group(rows,"D"):
        demand["committed"]=sum(t["committed"] for t in tasks if t["demand_id"]==demand["demand_id"])
    for k,row in rows.items():
        if row!=before.get(k) or k==target:
            tx.put(k,row,before.get(k,{}).get("version",0))
    verify(tx.view())
    changed=tx.pending
    seq=tx.sequence+1
    new=changed[target]["version"]
    entry=Entry(actor=actor.user_id,role=actor.role,timestamp=datetime.now(timezone.utc),
        reason=c.reason,quantity=quantity,prior_version=new-1,new_version=new,request_id=c.request_id,
        task_id=getattr(c,"task_id",None),sequence=seq,action=action,target=target,changes=changed)
    response=Result(request_id=c.request_id,sequence=seq,tasks=group(changed,"T"),
        stock=group(changed,"S"),requests=group(changed,"D"),plans=group(changed,"P"))
    return Commit(entry.model_dump(mode="json"),response.model_dump(mode="json"),signature)
class Service:
    def __init__(self,repository:Repository):
        self.repo=repository

    def execute(self,actor,action,payload):
        roles,model,_=COMMANDS[action]
        authorize(actor,roles)
        try:
            c=payload if isinstance(payload,model) else model.model_validate(payload)
        except ValidationError as exc:
            raise Error(422,str(exc)) from exc
        rid=str(c.request_id)
        signature=digest([actor.model_dump(),action,c.model_dump(mode="json")])

        def operation(tx):
            return stage_command(tx, actor, action, c, signature)

        try:
            receipt=self.repo.transaction(rid,operation)
        except Conflict as exc:
            raise Error(409,"Concurrent update. Refresh and retry.") from exc
        except ValueError as exc:
            raise Error(422,str(exc)) from exc
        require(receipt["fingerprint"]==signature,"Request ID reused with a different command or actor")
        return receipt["response"]

    def reconcile(self,actor):
        authorize(actor,READS["reconcile"])
        seq,rows,events=self.repo.audited_snapshot()
        problems=[]
        try:
            verify(rows)
            if seq!=len(events) or replay(events)!=rows:
                problems.append("Ledger and current state do not match")
        except (KeyError,TypeError,ValueError) as exc:
            problems.append(str(exc))
        return {"ok":not problems,"sequence":seq,"problems":problems}

    def read(self,actor,resource,identifier=None):
        authorize(actor,READS[resource])
        if resource=="reconcile":
            return self.reconcile(actor)
        if resource in ("events","ledger"):
            return [e for e in self.repo.ledger() if resource=="ledger" or e["request_id"]==str(identifier)]
        _,rows=self.repo.snapshot()
        if resource=="stock":
            return group(rows,"S")
        if resource=="requests":
            return group(rows,"D")
        if resource=="plans":
            return fetch(rows,"P#"+identifier)
        tasks=group(rows,"T")
        free=None
        if actor.role=="volunteer":
            profile=rows.get("CONFIG",{}).get("volunteers",{}).get(actor.user_id)
            require(profile is not None,"Volunteer not registered",code=403)
            free=profile["capacity"]-occupied(rows,actor.user_id)
            tasks=[t for t in tasks if t["owner_id"]==actor.user_id or
                (t["status"]=="OPEN" and profile["origin_id"] in (None,t["origin_id"]))]
        if resource=="task":
            t=fetch(rows,"T#"+identifier)
            require(t in tasks,"Private assignment",code=403)
            return t
        return {"tasks":tasks,"available_capacity":free}
