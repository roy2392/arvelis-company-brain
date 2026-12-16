import unittest
from unittest.mock import Mock,patch
import json
try:
    import mcp,opentelemetry.sdk
except ImportError:
    raise unittest.SkipTest('Install the Stage 6 dependencies')
from .run import run,turn,MeasuredGateway,Trace
from .policy import cited
from .cloud import HERE


class ExecutionTests(unittest.IsolatedAsyncioTestCase):
    async def test_offline_equivalence(self):
        actual=await run()
        saved=json.loads((HERE/'results.json').read_text())
        self.assertEqual(actual['turns'],[dict(t,verifiedBy='client only') for t in saved['turns']])

    async def test_wrong_persona_and_expired(self):
        g=MeasuredGateway()
        for ticket in [g.issue('B'),g.issue('A',ttl=-1)]:
            with self.assertRaises(ValueError):
                await turn(g,'', 'A',ticket,'renewal',Trace().tracer)
        self.assertFalse(g.audit)

    async def test_consent_failure_and_timeout(self):
        for err in [PermissionError,TimeoutError]:
            g=MeasuredGateway()
            cloud=Mock()
            cloud.state={'sessions':{}}
            cloud.respond.side_effect=err
            t=Trace()
            with self.assertRaises(err):
                await turn(g,'','A',g.issue('A'),'renewal',t.tracer,cloud)
            self.assertFalse(g.audit)
            self.assertFalse(any(r['operation']=='gateway.call' for r in t.records()))

    async def test_source_timeout(self):
        g=MeasuredGateway()
        with patch('stage6.run.lookup',side_effect=TimeoutError),self.assertRaises(TimeoutError):
            await turn(g,'','A',g.issue('A'),'renewal',Trace().tracer)

    async def test_corrupt_evidence_and_cross_user(self):
        g=MeasuredGateway()
        data=json.loads(json.dumps(g.execute('my_emea_renewals','A')))
        with self.assertRaises(ValueError):
            cited('renewal','B',data)
        data['rows'][0]['usageKeys'][0]='injected'
        with self.assertRaises(ValueError):
            cited('renewal','A',data)
