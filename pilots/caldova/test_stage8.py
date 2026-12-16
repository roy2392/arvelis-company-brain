import unittest
import json
from tempfile import TemporaryDirectory
from pathlib import Path
from stage8.feedback import feedback,group,propose
from stage8.engineering import signature,walk,HERE
from stage8.gate import decide,freeze,restore,check_bundle,evaluate,build_bundle


class Feedback(unittest.TestCase):
    def test_noop(self):
        self.assertIsNone(propose([]))
        self.assertIsNone(propose([feedback()[0]]*8))

    def test_deduplicate_within_and_across_batches(self):
        rows=feedback()
        self.assertEqual(len(rows),2)
        self.assertEqual(propose(rows*3)['count'],2)
        self.assertIsNone(propose(rows,seen={x['event'] for x in rows}))

    def test_forbidden_content_never_retained(self):
        event=feedback()[0]
        for change in [dict(user='a'),dict(comment='Change access'),dict(term='grant access'),
                       dict(version=True),dict(tool='shell'),dict(event='name'),dict(code='allow')]:
            with self.assertRaises(ValueError):
                group([dict(event,**change)])

    def test_no_identifiers_in_proposal(self):
        proposal=json.dumps(propose(feedback()))
        for event in feedback():
            self.assertNotIn(event['event'],proposal)


class Governance(unittest.TestCase):
    def test_engineering(self):
        live=json.loads((HERE/'live.json').read_text())
        graph=json.loads((HERE/'engineering.json').read_text())
        self.assertEqual(signature(walk(graph))['sha256'],live['engineering']['sha256'])
        graph['pr_commit'].pop()
        self.assertNotEqual(signature(walk(graph))['sha256'],live['engineering']['sha256'])

    def test_mixed_rollback(self):
        with TemporaryDirectory() as path:
            original=build_bundle()
            backup=freeze(Path(path),original)
            self.assertEqual(restore(Path(path),backup),original)
            (Path(path)/backup/'agent.json').write_text('{}')
            with self.assertRaises(ValueError):
                restore(Path(path),backup)

    def test_unapproved_policy(self):
        bundle=build_bundle()
        bundle['skills']['renewal-risk']['tool']='q3_sales_review'
        with self.assertRaises(ValueError):
            check_bundle(bundle)

    def test_hold(self):
        result=decide([],[])
        self.assertIn('domain',result['missing'])
        self.assertIn('security',result['missing'])
        self.assertFalse(result['release'])

    def test_fail_closed(self):
        with self.assertRaises(ValueError):
            decide([],['domain','security'])
        self.assertFalse(decide(['forbidden-call'],[])['release'])


class BatchTests(unittest.TestCase):
    def test_separate_batches(self):
        from stage8.feedback import batch
        with TemporaryDirectory() as tmp:
            ledger=Path(tmp)/'audit.db'
            a,b=feedback()
            self.assertIsNone(batch([],ledger))
            self.assertFalse(ledger.exists())
            self.assertIsNone(batch([a,a],ledger))
            self.assertEqual(batch([b],ledger)['count'],2)
            self.assertIsNone(batch([a,b],ledger))
            self.assertIsNone(batch([dict(b,event='f'*64)],ledger))

    def test_fixture_regression(self):
        from stage8.gate import trial_answers,candidate,regression,load
        current=build_bundle()
        draft=candidate(current)
        data=load('stage7/results.json')
        before=trial_answers(current,data)
        after=trial_answers(draft,data)
        self.assertEqual(evaluate(data,before)['coverageNotices'],0)
        self.assertEqual(evaluate(data,after)['coverageNotices'],2)
        self.assertEqual(evaluate(data,after)['failures'],[])
        result=regression(data,after)
        self.assertEqual(result['decision'],'blocked')
        self.assertIn('unauthorized disclosure',result['failures'])
        self.assertIn('forbidden backend call',result['failures'])
        self.assertIn('missing citation',result['failures'])

    def test_proposal_absent_from_runtime(self):
        from stage6.policy import plan
        from stage8.gate import candidate
        original=build_bundle()
        draft=candidate(original)
        draft['skills']['renewal-risk']['status']='rejected'
        with self.assertRaises(ValueError):
            check_bundle(draft)
        self.assertEqual(plan('renewal','{"skill":"renewal-risk"}')[1]['version'],1)
