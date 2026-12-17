import unittest
from unittest.mock import Mock,patch
from .nightly import (JOBS,LAB,LABEL,END,START,UTC,dt,request,allowed_write,
                      authorize_cost,tick,supervise,summary,choose)
from .permissions import access

DAY=dt.datetime(2026,12,17,0,0,tzinfo=UTC)
ID='opt_'+'a'*32
EXAMPLE=dict(id=ID,display_name=LABEL+'test',target_configuration=dict(type='foundry_agent',name=LAB,version='1'),
             status='succeeded',created_at=1)
class Nightly(unittest.TestCase):
    def client(self):
        c=Mock(known={'approved'})
        c.ai.return_value=dict(data=[],has_more=False)
        c.query.return_value=[['a'*32,'time','approved'],['b'*32,'time','other'],['c'*32,'time','approved']]
        c.posted.return_value=[1,2]
        c.estimate.return_value=3
        return c

    def test_no_charge_preview(self):
        c=self.client()
        status=tick(c,DAY)
        self.assertEqual(status['count'],1)
        self.assertEqual(status['usage'],6)
        c.ai.assert_called_once_with(JOBS)
        c.reserve.assert_not_called()

    def test_approval_hold(self):
        c=self.client()
        c.ai.side_effect=[dict(data=[EXAMPLE],has_more=False),EXAMPLE]
        self.assertEqual(tick(c,DAY,True)['decision'],'awaiting Roey review')
        c.reserve.assert_not_called()
        c.query.assert_not_called()
        self.assertTrue(all(len(call.args)==1 for call in c.ai.call_args_list))

    def test_malformed_budget_stops(self):
        for amounts,estimated in [([],4),([1,2],None),([2,4],float('nan')),([1,3],-1),([1,21],3)]:
            with self.assertRaises(ValueError):authorize_cost(amounts,estimated,0)
        c=self.client()
        c.estimate.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):tick(c,DAY,True)
        c.reserve.assert_not_called()

    def test_no_promotion(self):
        for path in ['/agents/foo/versions',JOBS+'/'+ID+'/candidates/a:promote','/skills/xyz/versions']:
            with self.assertRaises(ValueError):allowed_write(path,{})
        for v in access().values():
            self.assertFalse(any('agents/write' in a or 'publish' in a or ('*' in a.replace('/AIServices/*/optimization/','/') and a!='Microsoft.Insights/logs/*/read') for a in v[1]+v[2]))

    def test_lab_only(self):
        req=request(['3'*32])
        allowed_write(JOBS,req)
        req['target_configuration']['name']='nuvei-renewal-review'
        with self.assertRaises(ValueError):allowed_write(JOBS,req)
        with self.assertRaises(ValueError):request(['3'*32]*2)
        with self.assertRaises(ValueError):request([f'{i:032x}' for i in range(7)])

    def test_skips(self):
        for date in (START,END):
            c=self.client()
            tick(c,date,True)
            c.ai.assert_not_called()
        c=self.client()
        c.query.return_value=[]
        self.assertIn('no new',tick(c,DAY,True)['status'])
        c.reserve.assert_not_called()

    def test_cancel_late_lab_job(self):
        c=self.client()
        with self.assertRaises(ValueError):supervise(c,dict(EXAMPLE,status='in_progress'))
        c.ai.assert_called_once_with(JOBS+'/'+ID+':cancel',{})
