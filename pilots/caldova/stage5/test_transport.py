"""Additional gateway tests. Run in the MCP environment."""
import asyncio
import json
import time
import unittest
from unittest.mock import patch
try:
    import mcp
except ImportError:
    raise unittest.SkipTest('Run these tests with the MCP SDK installed')
from .gateway import Gateway, CURRENT, TOOLS


class GatewayTest(unittest.IsolatedAsyncioTestCase):
    async def test_expiration_after_read(self):
        g=Gateway()
        key=g.issue('A')
        CURRENT.set(key)
        def revoke(*args):
            g.tickets.pop(key)
            return {'status':'synthetic','secret':'marker'}
        with patch.object(g,'execute',revoke):
            self.assertEqual((await g.run(TOOLS[1])),{'status':'withheld','simulation':True})
        self.assertNotIn(key,json.dumps(list(g.audit)))

    async def test_late_completion_does_not_leak_or_retry(self):
        g=Gateway(timeout=.01)
        CURRENT.set(g.issue('A'))
        def slow(*args):
            time.sleep(.10)
            return {'status':'synthetic','secret':'marker'}
        with patch.object(g,'execute',side_effect=slow) as run:
            for tool in TOOLS:
                self.assertEqual((await g.run(tool))['reason'],'timeout')
                self.assertEqual((await g.run(tool))['status'],'withheld')
                await asyncio.sleep(.14)
            self.assertEqual(run.call_count,len(TOOLS))
        self.assertNotIn('marker',json.dumps(list(g.audit)))

    async def test_bad_data_sanitized(self):
        g=Gateway()
        CURRENT.set(g.issue('A'))
        with patch.object(g,'execute',side_effect=ValueError('unsafe detail')):
            self.assertEqual(await g.run(TOOLS[1]),{'status':'withheld','reason':'verification failed','simulation':True})

    async def test_margin_never_calls_sources(self):
        g=Gateway()
        with patch('stage5.gateway.review',side_effect=AssertionError) as r,patch('stage5.gateway.answer') as a:
            for p in 'AB':
                CURRENT.set(g.issue(p))
                self.assertEqual((await g.run(TOOLS[2]))['status'],'denied')
            a.assert_not_called()
            r.assert_not_called()
