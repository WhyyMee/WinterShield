"""Capture real stage durations and inventory transitions for the isolated /design specimens."""
from pathlib import Path
import json
import time
from unittest.mock import patch
from backend.wintershield import optimizer
from backend.wintershield.planning import load_snapshot, ROOT
from scripts.replan_cases import scenario, COORD

def capture(item):
    svc = scenario(item, 'reduction')
    assert svc.reconcile(COORD)['ok']
    events = svc.repo.ledger()
    stocks = {}
    frames = []
    for event in events:
        for key, row in event['changes'].items():
            if key.startswith('S#'):
                stocks[key] = row
        if event['action'] in ('draft', 'plans/approve', 'tasks/pickup', 'tasks/handoff'):
            values = [sum(row[b] for row in stocks.values()) for b in ('available','reserved','in_transit','delivered')]
            if not frames or values != frames[-1]:
                frames.append(values)
    elapsed = []
    stage = optimizer._stage
    def timed(*args):
        start = time.perf_counter_ns()
        result = stage(*args)
        elapsed.append(round((time.perf_counter_ns()-start)/1e6,3))
        return result
    snapshot = load_snapshot(item)
    with patch.object(optimizer, '_stage', timed):
        result = optimizer.optimize(snapshot)
    reference = json.loads((ROOT/'results'/'phase3'/item/'planning'/'optimized.json').read_text())
    assert result == reference
    return {'frames':frames, 'stage_ms':elapsed,'snapshot_id':result['snapshot_id'],
            'entries':[{key:e[key] for key in ('sequence','actor','action','quantity','new_version')} for e in events[-9:]]}

if __name__=='__main__':
    path=ROOT/'frontend/app/design/capture.json'
    data={item:capture(item) for item in ('blanket','jacket')}
    path.write_text(json.dumps(data,indent=2)+'\n')
    for item,c in data.items():
        print(item,c['frames'],c['stage_ms'])

