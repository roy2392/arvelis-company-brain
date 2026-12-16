"""Exercise failure handling and restore in a disposable local workspace."""
import asyncio
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch,Mock
from stage5.gateway import Gateway,CURRENT
from stage6.cloud import guard
from stage6.run import Trace,turn
from stage7.acceptance import run as replay
from .engineering import HERE
from .gate import (build_bundle,candidate,check_bundle,decide,digest,evaluate,freeze,
                   load,regression,restore,trial_answers,reference)
from .feedback import feedback,propose


async def drills():
    g=Gateway()
    outcomes={}
    key=g.issue('A')
    ctx=CURRENT.set(key)
    try:
        for scenario,method in [('source outage','pilot.answer.read_table'),
                                ('capacity paused','pilot.answer.query')]:
            g.live=True
            with patch(method,side_effect=ConnectionError(scenario)) as problem:
                if scenario=='source outage':
                    from pilot.answer import get_scope
                    from pilot.semantic import check_model
                    rows=get_scope('A',False)
                    saved=check_model()
                    with patch('pilot.answer.get_scope',return_value=rows),patch('pilot.answer.token'), \
                         patch('pilot.answer.check_model',return_value=saved):
                        answer=await g.run('my_emea_renewals')
                else:
                    answer=await g.run('my_emea_renewals')
                guard(problem.called and answer['status']=='withheld' and 'rows' not in answer and 'exposed' not in answer)
                outcomes[scenario]='withheld'
        g.live=False
        CURRENT.set(g.issue('A',ttl=-1))
        with patch.object(g,'execute') as execute:
            answer=await g.run('my_emea_renewals')
            guard(not execute.called and answer['status']=='withheld')
            outcomes['stale ticket']='withheld before source'
        CURRENT.set(key)
        from pilot.answer import get_scope
        before=get_scope('A',False)
        with patch('pilot.answer.get_scope',side_effect=[before,before[1:]]), \
             patch('pilot.answer.check_model',return_value=check_model()),patch('pilot.answer.token'), \
             patch('pilot.answer.read_table',side_effect=lambda k:tables[k]):
            from pilot.model import generate
            tables=generate()
            g.live=True
            answer=await g.run('my_emea_renewals')
            guard(answer['status']=='withheld' and 'rows' not in answer and 'exposed' not in answer)
            outcomes['ACL change during read']='withheld'
        from pilot.index import events
        # Older active versions arrive after denials. Compare the known probe to the saved scope.
        history=[r for r in events(tables) if r[0]=='probe-revoked']
        guard(history[-1][3]=='active' and max(history,key=lambda r:r[2])[3]=='revoked')
        guard(all(r['RecordKey']!='probe-revoked' for r in before))
        outcomes['delayed grant']='newer revocation retained'
        cloud=Mock()
        cloud.state={'sessions':{}}
        cloud.respond.side_effect=TimeoutError()
        with patch('stage6.run.lookup') as lookup:
            try:
                await turn(g,'','A',key,'renewal',Trace().tracer,cloud)
                raise AssertionError('Unexpected result')
            except TimeoutError:
                guard(not lookup.called)
                outcomes['model timeout']='no gateway call'
    finally:
        CURRENT.reset(ctx)
    return outcomes


def switch(root,key):
    # Validate all files before atomically swapping the local rehearsal pointer.
    restore(root,key)
    target=root/'next'
    target.write_text(key)
    os.replace(target,root/'current')


def active(root):
    return restore(root,(root/'current').read_text())


async def run():
    start=reference()
    check_bundle(build_bundle())
    live=load('stage8/live.json')
    guard(live['metadata']==dict(events=45,scopesMatched=2,unknownRows=0) and live['foundry']['matches'])
    baseline=build_bundle()
    report=dict(release='hold',pilot='limited synthetic',proposal=propose(feedback()),drills=await drills())
    with TemporaryDirectory() as tmp:
        root=Path(tmp)
        original=freeze(root,baseline)
        proposed=freeze(root,candidate(baseline))
        report.update(baselineHash=original,candidateHash=proposed)
        switch(root,original)
        for stage,key in [('baseline',original),('candidate',proposed),('restored',original)]:
            switch(root,key)
            bundle=active(root)
            result=await replay(False)
            answers=trial_answers(bundle,result)
            metrics=evaluate(result,answers)
            guard(not metrics['failures'] and not metrics['release'])
            report[stage]=metrics
            if stage=='candidate':
                guard(metrics['coverageNotices']==2)
                report['negativeControl']=regression(result,answers)
                guard(report['negativeControl']['decision']=='blocked')
                # A rejected skill/catalog change must fail validation before it can be selected.
                corrupt=candidate(baseline)
                corrupt['skills']['renewal-risk']['tool']='restricted_margin'
                corrupt['catalog']['cases']['tool']='acme_h2'
                rejected=freeze(root,corrupt)
                try:
                    switch(root,rejected)
                    raise AssertionError('Bad configuration accepted')
                except ValueError:
                    guard(digest(active(root))==proposed)
            if stage=='restored':
                guard(bundle==baseline and metrics['coverageNotices']==0)
        report['restoredHash']=digest(active(root))
        guard(report['restoredHash']==original and reference()==start)
    report['liveChecks']=live
    report['runtimeChanged']=False
    return report


if __name__=='__main__':
    output=asyncio.run(run())
    (HERE/'report.json').write_text(json.dumps(output,indent=2)+'\n')
    print(output['drills'],output['negativeControl']['failures'])
