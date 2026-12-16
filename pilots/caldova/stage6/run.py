"""Bounded live run, or deterministic local replay. A single operator runs one pilot at a time."""
import argparse
import asyncio
from contextlib import contextmanager
from datetime import datetime,timezone
import json
import time
import fcntl
from opentelemetry.sdk.trace import TracerProvider
from opentelemetry.sdk.trace.export import SimpleSpanProcessor
from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
from stage5.check_mcp import host
from stage5.gateway import Gateway
from .bridge import lookup
from .cloud import Cloud,guard,HERE,STATE
from .policy import plan,resolve,cited,ROUTES,ONTOLOGY,MANIFEST

@contextmanager
def span(tracer,name,**tags):
    with tracer.start_as_current_span(name,attributes=tags,record_exception=False,
                                     set_status_on_exception=False) as s:
        try:
            yield s
        except BaseException:
            s.set_attribute('outcome','withheld')
            raise


class MeasuredGateway(Gateway):
    # This sequential pilot binds one operation to the active client span.
    parent=None

    def execute(self,tool,persona):
        if self.parent is None or tool!='my_emea_renewals':
            return super().execute(tool,persona)
        from opentelemetry.trace import use_span
        tracer,request=self.parent
        with use_span(request,end_on_exit=False,record_exception=False,set_status_on_exception=False):
            with span(tracer,'source.renewals',live=self.live) as source:
                result=super().execute(tool,persona)
                source.set_attribute('outcome',result['status'])
                return result


class Trace:
    def __init__(self):
        self.sink=InMemorySpanExporter()
        self.provider=TracerProvider()
        self.provider.add_span_processor(SimpleSpanProcessor(self.sink))
        self.tracer=self.provider.get_tracer('nuvei.pilot','1.0')

    def records(self):
        return [dict(trace=f'{s.context.trace_id:032x}',id=f'{s.context.span_id:016x}',
                     parent=f'{s.parent.span_id:016x}' if s.parent else None,
                     operation=s.name,ms=round((s.end_time-s.start_time)/1e6,2),
                     attributes=dict(s.attributes)) for s in self.sink.get_finished_spans()]


async def turn(g,url,persona,ticket,q,tracer,cloud=None):
    with span(tracer,'request',simulation=True,model=bool(cloud)) as request:
        with span(tracer,'context.authorize'):
            guard(g.valid(ticket) and g.tickets[ticket].persona==persona)
        with span(tracer,'domain.select') as domain:
            if cloud:
                item=cloud.state['sessions'].get(persona,{})
                if 'pending' in item:
                    guard(q==item['pending']['question'])
                    args=item['pending']['arguments']
                    domain.set_attribute('resumed',True)
                else:
                    args=await asyncio.to_thread(cloud.respond,persona,q)
            else:
                args=json.dumps({'skill':ROUTES[q]})
        with span(tracer,'skill.validate') as approved:
            skill,rule=plan(q,args)
            approved.set_attribute('skill',skill)
            approved.set_attribute('version',rule['version'])
        with span(tracer,'ontology.resolve',required=rule['status']=='approved'):
            resolve(rule)
        with span(tracer,'gateway.call',tool=rule['tool'],count=1) as call:
            before=len(g.audit)
            g.parent=(tracer,call)
            try:
                result=await asyncio.wait_for(lookup(url,ticket,rule['tool']),105)
            finally:
                g.parent=None
            guard(len(g.audit)==before+1 and g.audit[-1]['operation']==rule['tool']
                  and g.audit[-1]['decision']==result['status'])
            guard(result['status'] in ('synthetic','denied'))
            if result['status']=='denied':
                with span(tracer,'policy.deny'):
                    guard(q=='margin' or (persona=='B' and q in ('sales','slips')))
            else:
                guard(result['readMode'].startswith('live' if q in ('renewal','support') else 'Fabric')
                      if g.live else result['readMode'].startswith('offline'))
            call.set_attribute('outcome',result['status'])
        with span(tracer,'evidence.validate') as proof:
            answer,refs=cited(q,persona,result)
            proof.set_attribute('citationCount',len(refs))
        with span(tracer,'compose.verify'):
            guard(g.valid(ticket))
            if cloud:
                await asyncio.to_thread(cloud.respond,persona,q,answer)
            guard(g.valid(ticket))
        request.set_attribute('outcome',result['status'])
        return dict(question=q,answer=answer,refs=refs,skill=skill,tool=rule['tool'],
                    decision=result['status'],verifiedBy='Foundry + client' if cloud else 'client only')


async def run(live=False,foundry=False):
    guard(not foundry or live)
    cloud=Cloud() if foundry else None
    g=MeasuredGateway(live)
    trace=Trace()
    turns=[]
    def report():
        return dict(checkedAt=datetime.now(timezone.utc).isoformat(),liveFabric=live,foundry=bool(cloud),
                    ontology=ONTOLOGY,manifest=MANIFEST,turns=turns,
                    modelCalls=cloud.state['requests'] if cloud else [],audit=list(g.audit))
    async with host(g) as url:
        try:
            for p in 'AB':
                ticket=g.issue(p)
                with span(trace.tracer,'simulation.session'):
                    for q in (['renewal','support','margin'] if p=='A' else ['renewal','sales']):
                        model=cloud if q in ('renewal','support') else None
                        entry=await turn(g,url,p,ticket,q,trace.tracer,model)
                        turns.append(dict(profile=p,**entry))
                        print(p,q,entry['decision'],entry['verifiedBy'],flush=True)
                        if cloud:
                            STATE.with_name('s6-progress.json').write_text(json.dumps(report(),indent=2))
                g.tickets.pop(ticket)
        finally:
            if cloud:
                STATE.with_name('s6-traces.json').write_text(json.dumps(trace.records(),indent=2))
    data=report()
    if cloud:
        guard(len(data['modelCalls'])==6 and len(turns)==5)
        (HERE/'results.json').write_text(json.dumps(data,indent=2)+'\n')
        (HERE/'traces.json').write_text(json.dumps(trace.records(),indent=2)+'\n')
    return data


if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--live',action='store_true')
    parser.add_argument('--foundry',action='store_true')
    args=parser.parse_args()
    if args.foundry:
        STATE.parent.mkdir(exist_ok=True)
        with STATE.with_suffix('.lock').open('a') as lock:
            fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
            asyncio.run(run(args.live,args.foundry))
    else:
        asyncio.run(run(args.live))
