"""All commands use the same public service and selectable repository."""
from concurrent.futures import ThreadPoolExecutor
from random import Random
from threading import Barrier
from uuid import uuid4

import pytest

from backend.wintershield.service import Service,Error,demand_id
from backend.wintershield.state import replay,verify
from scripts.seed_demo import COORD as C,command as cmd,volunteer,seed

V,W=volunteer("V0"),volunteer("V1")
A,B=demand_id("A","blanket"),demand_id("B","blanket")
TIME="2026-12-18T12:00:00+05:30"
BUCKETS=("available","reserved","in_transit","delivered")


def stock(q=50,version=0,direction="add"):
    return cmd(version,origin_id="O",item="blanket",quantity=q,direction=direction)


def report(s="A",q=30,version=0):
    return cmd(version,shelter_id=s,zone_id="Z",reported_at=TIME,item="blanket",requested=q)


def prepare(svc,n=2,capacity=30):
    svc.execute(C,"setup",cmd(volunteers={f"V{i}":{"capacity":capacity} for i in range(n)}))
    svc.execute(C,"stock/adjust",stock())
    svc.execute(C,"requests/revise",report())
    svc.execute(C,"requests/revise",report("B",10))
    return svc


def draft(svc,lines=((A,30),),name="p"):
    return svc.execute(C,"draft",cmd(plan_id=name,lines=[{"origin_id":"O","demand_id":d,"quantity":q}
              for d,q in lines]))["plans"][0]


def approve(p):
    return cmd(p["version"],plan_id=p["plan_id"],snapshot_version=p["snapshot_version"])


def start(svc,**options):
    prepare(svc,**options)
    return svc.execute(C,"plans/approve",approve(draft(svc)))["tasks"][0]


def task(t,**kw):
    return cmd(t["version"],task_id=t["task_id"],**kw)


def act(svc,t,op,who=V,**kw):
    out=svc.execute(who,"tasks/"+op,task(t,**kw))
    return next(r for r in out["tasks"] if r["task_id"]==t["task_id"])


def collect(svc):
    return act(svc,act(svc,start(svc),"claim"),"pickup")


def assert_clean(svc):
    seq,rows,events=svc.repo.audited_snapshot()
    assert seq==len(events)
    assert replay(events)==rows
    verify(rows)
    for key,row in rows.items():
        if key.startswith("S#"):
            values=[row[k] for k in BUCKETS]
            assert all(type(v) is int and v>=0 for v in values)
            assert sum(values)==row["net_donations"]


def buckets(svc,expected):
    assert tuple(svc.read(C,"stock")[0][k] for k in BUCKETS)==expected
    assert_clean(svc)
    assert svc.reconcile(C)["ok"]


def resolution(svc,did,q):
    return dict(destination_request_id=did,destination_version=svc.repo.get("D#"+did)["version"],quantity=q)


@pytest.mark.parametrize("branch",["redirect","return"])
def test_worked_example(svc,branch):
    t=start(svc)
    buckets(svc,(20,30,0,0))
    t=act(svc,t,"claim")
    buckets(svc,(20,30,0,0))
    t=act(svc,t,"pickup")
    buckets(svc,(20,0,30,0))
    r=svc.execute(C,"requests/revise",report(q=20,version=2))
    assert r["tasks"][0]["status"]=="NEEDS_REVIEW"
    buckets(svc,(20,0,30,0))
    with pytest.raises(Error) as err:
        act(svc,t,"handoff",request_revision=1,accepted=30)
    assert err.value.status==409
    approved=svc.execute(C,"tasks/resolve",task(r["tasks"][0],**resolution(svc,A,20)))
    first=next(x for x in approved["tasks"] if x["quantity"]==20)
    extra=next(x for x in approved["tasks"] if x["quantity"]==10)
    assert extra["status"]=="NEEDS_REVIEW"
    act(svc,first,"handoff",request_revision=2,accepted=20)
    buckets(svc,(20,0,10,20))
    assert svc.read(V,"tasks")["available_capacity"]==20
    if branch=="redirect":
        routed=act(svc,extra,"resolve",C,**resolution(svc,B,10))
        buckets(svc,(20,0,10,20))
        act(svc,routed,"handoff",accepted=10,request_revision=1)
        buckets(svc,(20,0,0,30))
    else:
        svc.execute(C,"requests/revise",report("B",0,1))
        with pytest.raises(Error):
            act(svc,extra,"resolve",C,**resolution(svc,B,10))
        pending=act(svc,extra,"return")
        buckets(svc,(20,0,10,20))
        assert svc.read(V,"tasks")["available_capacity"]==20
        act(svc,pending,"confirm-return",C,origin_id="O",received=10)
        buckets(svc,(30,0,0,20))
    assert svc.read(V,"tasks")["available_capacity"]==30


@pytest.mark.parametrize("count",[2,10,50])
def test_race_200_rounds_each(repositories,count):
    with ThreadPoolExecutor(count) as pool:
        for _ in range(200):
            svc=Service(repositories())
            t=start(svc,n=count)
            gate=Barrier(count,timeout=60)
            def claim(i,gate=gate,svc=svc,t=t):
                who=volunteer(f"V{i}")
                data=task(t)
                gate.wait()
                try:
                    return 200,svc.execute(who,"tasks/claim",data)
                except Error as exc:
                    return exc.status,exc.body
            result=list(pool.map(claim,range(count)))
            assert [code for code,_ in result].count(200)==1
            current=svc.read(C,"task",t["task_id"])
            assert current["status"]=="CLAIMED"
            assert current["owner_id"]=="V"+str(next(i for i,r in enumerate(result) if r[0]==200))
            for code,body in result:
                if code!=200:
                    assert code==409 and body["current"]=={**current,"owner_id":None}
            assert len(svc.repo.ledger())==7
            assert_clean(svc)


@pytest.mark.parametrize("change",["stock","demand","unrelated"])
def test_stale_approval_atomic(svc,change):
    prepare(svc)
    p=draft(svc)
    buckets(svc,(50,0,0,0))
    if change=="stock":
        svc.execute(C,"stock/adjust",stock(1,1))
    else:
        svc.execute(C,"requests/revise",report("B" if change=="unrelated" else "A",9,1))
    before=svc.repo.audited_snapshot()
    with pytest.raises(Error) as er:
        svc.execute(C,"plans/approve",approve(p))
    assert er.value.status==409 and er.value.body["current"]
    assert svc.repo.audited_snapshot()==before


@pytest.mark.parametrize("op",["release","handoff"])
def test_capacity_recovery(svc,op):
    prepare(svc)
    p=draft(svc,[(A,30),(B,10)])
    tasks=svc.execute(C,"plans/approve",approve(p))["tasks"]
    a,b=sorted(tasks,key=lambda t:-t["quantity"])
    a=act(svc,a,"claim")
    with pytest.raises(Error,match="Capacity"):
        act(svc,b,"claim")
    if op=="release":
        act(svc,a,"release")
        buckets(svc,(10,40,0,0))
    else:
        act(svc,act(svc,a,"pickup"),"handoff",accepted=30,request_revision=1)
        buckets(svc,(10,10,0,30))
    assert act(svc,b,"claim")["owner_id"]=="V0"
    assert svc.read(V,"tasks")["available_capacity"]==20


@pytest.mark.parametrize("q",[0,10,30,40])
def test_uncollected_revision(svc,q):
    act(svc,start(svc),"claim")
    result=svc.execute(C,"requests/revise",report(q=q,version=2))
    keep=min(q,30)
    buckets(svc,(50-keep,keep,0,0))
    assert svc.read(V,"tasks")["available_capacity"]==30-keep
    if keep:
        t=next(x for x in result["tasks"] if x["status"]=="NEEDS_REVIEW")
        with pytest.raises(Error):
            act(svc,t,"pickup")
        t=act(svc,t,"resolve",C,**resolution(svc,A,keep))
        assert t["status"]=="CLAIMED"
        act(svc,t,"void",C)
    buckets(svc,(50,0,0,0))


def test_partial_handoff_then_invalid_revision(svc):
    t=collect(svc)
    act(svc,t,"handoff",request_revision=1,accepted=12)
    buckets(svc,(20,0,18,12))
    assert svc.read(V,"tasks")["available_capacity"]==12
    d=svc.repo.get("D#"+A)
    with pytest.raises(Error):
        svc.execute(C,"requests/revise",report(q=11,version=d["version"]))
    buckets(svc,(20,0,18,12))


@pytest.mark.parametrize("op",["release","void","pickup","claim","confirm-return"])
def test_illegal_after_pickup(svc,op):
    t=collect(svc)
    with pytest.raises(Error):
        act(svc,t,op,C if op in ("void","confirm-return") else V,
            **({"origin_id":"O","received":30} if op=="confirm-return" else {}))
    buckets(svc,(20,0,30,0))


@pytest.mark.parametrize("q",[-1,0,2.5,True,"5",None])
def test_bad_quantities(svc,q):
    with pytest.raises(Error) as ex:
        svc.execute(C,"stock/adjust",stock(q))
    assert ex.value.status==422 and svc.repo.ledger()==[]


def test_no_consumption_of_reserved(svc):
    start(svc)
    with pytest.raises(Error):
        svc.execute(C,"stock/adjust",stock(21,2,"remove"))
    buckets(svc,(20,30,0,0))


def test_idempotency_and_detached_ledger(svc):
    data=stock()
    original=svc.execute(C,"stock/adjust",data)
    svc.execute(C,"stock/adjust",stock(1,1))
    assert svc.execute(C,"stock/adjust",data)==original
    with pytest.raises(Error) as exc:
        svc.execute(C,"stock/adjust",{**data,"quantity":5})
    assert exc.value.status==409
    history=svc.repo.ledger()
    history[0]["changes"].clear()
    assert svc.repo.ledger()[0]["changes"]
    assert_clean(svc)


def test_transaction_rollback(repositories):
    repo=repositories()
    def fail(tx):
        tx.put("first",{"qty":1},0)
        tx.put("second",{"qty":2},0)
        raise RuntimeError("abort")
    with pytest.raises(RuntimeError):
        repo.transaction(str(uuid4()),fail)
    assert repo.audited_snapshot()==(0,{},[])


def test_bad_capacity_race_distinct_tasks(svc):
    prepare(svc)
    p=draft(svc,[(A,25),(B,10)])
    loads=svc.execute(C,"plans/approve",approve(p))["tasks"]
    gate=Barrier(2,timeout=10)
    def attempt(t):
        gate.wait()
        try:
            act(svc,t,"claim")
            return 200
        except Error as e:
            return e.status
    with ThreadPoolExecutor(2) as pool:
        assert sorted(pool.map(attempt,loads))==[200,409]
    assert_clean(svc)


@pytest.mark.parametrize("kind",["blanket","jacket"])
def test_seed_approves_atomically(svc,kind):
    p=seed(svc,kind)
    response=svc.execute(C,"plans/approve",approve(p))
    assert len(response["tasks"])==len(p["lines"])
    assert all(t["item"]==kind for t in response["tasks"])
    assert_clean(svc)


def test_1000_seeded_sequences(repositories):
    rng=Random(20261218)
    successes=failures=0
    for _ in range(1000):
        svc=Service(repositories())
        prepare(svc,capacity=rng.randint(20,40))
        assert_clean(svc)
        p=draft(svc,[(A,rng.randint(5,30)),(B,rng.randint(1,10))])
        assert_clean(svc)
        svc.execute(C,"plans/approve",approve(p))
        assert_clean(svc)
        for _step in range(12):
            loads=svc.read(C,"tasks")["tasks"]
            active=[t for t in loads if t["status"] not in ("RETURNED","VOIDED","DELIVERED")]
            t=rng.choice(active or loads)
            q=t["quantity"]
            owner=V if t["owner_id"]=="V0" else W
            who=owner if t["owner_id"] else rng.choice([V,W])
            choices={"OPEN":["claim","claim","void"],"CLAIMED":["pickup","pickup","release"],
                "IN_TRANSIT":["handoff","handoff","return"],"NEEDS_REVIEW":["resolve","return","void"],
                "RETURN_PENDING":["confirm-return"]}
            op=rng.choice(choices.get(t["status"],["claim"]))
            roll=rng.random()
            before=svc.repo.audited_snapshot()
            try:
                if roll<.15:
                    d=svc.repo.get("D#"+t["demand_id"])
                    svc.execute(C,"requests/revise",report(t["shelter_id"],rng.randint(0,35),d["version"]))
                elif roll<.23:
                    s=svc.repo.get("S#O#blanket")
                    svc.execute(C,"stock/adjust",stock(rng.randint(1,50),s["version"],rng.choice(["add","remove"])))
                else:
                    if roll<.39:
                        op=rng.choice(["void","handoff","release","claim","pickup"])
                        who=rng.choice([V,W])
                    if op in ("void","confirm-return","resolve"):
                        who=C
                    kwargs={}
                    if op=="handoff":
                        kwargs=dict(accepted=rng.randint(1,q),request_revision=t["request_revision"])
                    elif op=="resolve":
                        kwargs=resolution(svc,rng.choice([A,B]),rng.randint(1,q) if t["collected"] else q)
                    elif op=="confirm-return":
                        kwargs=dict(origin_id="O",received=q)
                    act(svc,t,op,who,**kwargs)
                successes+=1
                assert len(svc.repo.ledger())==before[0]+1
            except Error as exc:
                failures+=1
                assert exc.status in (403,409)
                assert svc.repo.audited_snapshot()==before
            assert_clean(svc)
    assert successes>1000 and failures>1000
