"""Observe only the recorded experiment, with automatic early cancellation."""
from .optimize import *
from ..cloud import ARM,BASE,call

def cost():
    from datetime import datetime,timezone
    end=datetime.now(timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')
    r=call(ARM,BASE+'/providers/microsoft.insights/metrics?api-version=2023-10-01&metricnames=FoundryModelEstimatedCost&timespan=2026-12-13T00:00:00Z/'+end+'&interval=FULL&aggregation=Total')
    return sum(float(row.get('total') or 0) for x in r['value'] for s in x['timeseries'] for row in s['data'])

def get():
    job=json.loads((STATE/'job.json').read_text())
    check(job['target_configuration']['name']==LAB and re.fullmatch(r'opt_[a-f0-9]+',job['id']),'Unexpected job')
    response=foundry(JOBS+'/'+job['id'])
    check(response['id']==job['id'],'Job mismatch')
    (STATE/'latest.json').write_text(json.dumps(response,indent=2))
    return response

def watch():
    i=0
    while True:
        try:
            j=get()
            print(j['status'],j.get('run_duration_ms'),str(j.get('activity_progress'))[:300],flush=True)
            if j['status'] in ('succeeded','failed','cancelled','skipped'):
                print(str(j.get('error',''))[:450],str(j.get('result'))[:280])
                return
            elapsed=time.time()-j['created_at']
            if elapsed>900 or (i%3==0 and cost()>=15):
                print('Stopping at experiment guard',flush=True)
                foundry(JOBS+'/'+j['id']+':cancel',{})
                return
        except (Failure,TimeoutError) as e:print('Monitor read:',e,flush=True)
        i+=1
        time.sleep(15)

if __name__=='__main__':watch()
