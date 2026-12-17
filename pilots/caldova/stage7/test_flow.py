import json
import unittest
from unittest.mock import patch
try:
    import mcp,opentelemetry.sdk
except ImportError:
    raise unittest.SkipTest('Install stage6/requirements.txt')
from .live import validate,respond,HERE,routes,compose
from .acceptance import run


class SystemChecks(unittest.IsolatedAsyncioTestCase):
    async def test_offline_http_matches_capture(self):
        saved=json.loads((HERE/'results.json').read_text())
        local=await run(False)
        for key in ['sales','renewals','partner']:
            self.assertEqual(saved[key],local[key])
        self.assertEqual([(r['operation'],r['decision']) for r in saved['audit']],
                         [(r['operation'],r['decision']) for r in local['audit']])

    def test_reject_identity_and_route_change(self):
        for name,r in routes().items():
            args=json.dumps({'skill':r['skill']})
            validate(name,args,r['persona'])
            with self.assertRaises(ValueError):
                validate(name,args,'A' if r['persona']=='B' else 'B')
            with self.assertRaises(ValueError):
                validate(name,json.dumps({'skill':r['skill'],'persona':'A'}),r['persona'])
            with self.assertRaises(ValueError):
                validate(name,'{"skill":"renewal-risk"}',r['persona'])

    def test_budget_without_network(self):
        with patch('stage7.live.api') as api,self.assertRaises(ValueError):
            respond({'calls':[{}]*8},'A','sales','plan','input')
        api.assert_not_called()

    def test_no_hidden_margin(self):
        data=json.loads((HERE/'results.json').read_text())
        d=json.loads(json.dumps(data['partner']['deals']))
        d['deals'][0]['marginUsd']=1
        with self.assertRaises(ValueError):
            compose('acme',d,data)

    def test_revoke_between_turns(self):
        data=json.loads((HERE/'results.json').read_text())
        s=json.loads(json.dumps(data['partner']['cases']))
        s['cases'][0]['account']='acct-26'
        with self.assertRaises(ValueError):
            compose('cases',s,data)
