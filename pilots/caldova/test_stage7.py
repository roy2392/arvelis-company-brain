import unittest
from copy import deepcopy
from stage7.partner import Partner, TEST_POLICY, CASES, LINKS
from stage7.reconcile import reconcile_sales, reconcile_renewal
from stage5.review import review
from pilot.model import generate


class PartnerTests(unittest.TestCase):
    def setUp(self):
        self.p=Partner()
        self.access={'acct-19','acct-26','acct-134','acct-278','acct-376'}
        self.p.scope=lambda: self.access.copy()

    def test_deals_and_followup(self):
        deals=self.p.start('thread','B')
        self.assertEqual({d['account'] for d in deals['deals']},{'acct-19','acct-26','acct-134','acct-278'})
        self.assertEqual(len(deals['deals']),4)
        self.assertEqual(deals['margin'],'denied')
        self.assertFalse(any('margin' in d for d in deals['deals']))
        self.access.remove('acct-26')
        cases=self.p.follow('thread','B',TEST_POLICY)
        self.assertEqual((cases['accounts'],cases['count']),(2,3))
        self.assertTrue(all(c['account']!='acct-26' and c['priority']=='P1' for c in cases['cases']))
        self.assertEqual(self.p.calls.count('SAP'),0)
        self.assertEqual(self.p.calls.count('Service Cloud'),1)

    def test_no_signed_definition(self):
        self.p.start('t','B')
        self.assertEqual(self.p.follow('t','B')['status'],'unavailable')
        self.assertNotIn('Service Cloud',self.p.calls)

    def test_no_replay_or_cross_session(self):
        self.p.start('t','B')
        for key,p in [('other','B'),('t','A')]:
            self.assertEqual(self.p.follow(key,p,TEST_POLICY)['status'],'denied')
        self.p.follow('t','B',TEST_POLICY)
        self.assertEqual(self.p.follow('t','B',TEST_POLICY)['status'],'denied')

    def test_expiry(self):
        self.p.start('t','B')
        self.p.now=lambda:float('inf')
        self.assertEqual(self.p.follow('t','B',TEST_POLICY)['status'],'denied')
        self.assertNotIn('Service Cloud',self.p.calls)

    def test_revoke_all(self):
        self.p.start('t','B')
        self.access.clear()
        self.assertEqual(self.p.follow('t','B',TEST_POLICY)['status'],'denied')
        self.assertNotIn('Service Cloud',self.p.calls)

    def test_grant_after_turn_one(self):
        self.access.remove('acct-26')
        self.p.start('t','B')
        self.access.add('acct-26')
        self.assertNotIn('acct-26',str(self.p.follow('t','B',TEST_POLICY)))

    def test_similar_partner_and_duplicate(self):
        self.p.links=[*LINKS,LINKS[0]]
        self.assertEqual(len(self.p.start('t','B')['deals']),4)
        self.p.links.append((LINKS[0][0],'acme-group'))
        with self.assertRaises(ValueError):
            self.p.start('other','B')

    def test_finance_separate(self):
        self.assertEqual(self.p.start('other','A')['status'],'denied')
        self.assertEqual(self.p.calls,[])
        control=self.p.finance_control()
        self.assertTrue(control and all('marginUsd' in x for x in control))
        self.assertEqual(self.p.calls,['SAP'])

    def test_missing_owner_or_link(self):
        for field in ('owner','source'):
            self.p.cases=deepcopy(CASES)
            self.p.cases[0][field]=''
            self.p.start('t','B')
            with self.assertRaises(ValueError):
                self.p.follow('t','B',TEST_POLICY)


class ReconciliationTests(unittest.TestCase):
    def test_reopened_excluded(self):
        r=review('A')
        tables=generate()
        key=r['deals'][0]['id']
        with self.assertRaises(ValueError):
            reconcile_sales(r,tables,reopened={key})
        r['deals']=r['deals'][1:]
        self.assertEqual(reconcile_sales(r,tables,reopened={key})['deals'],2)

    def test_changed_sales(self):
        r=review('A')
        r['regions'][0]['booked']+=1
        with self.assertRaises(ValueError):
            reconcile_sales(r,generate())

    def test_missing_target(self):
        t=generate()
        t['targets'].pop()
        with self.assertRaises(ValueError):
            reconcile_sales(review('A'),t)


class IntegrityTests(unittest.TestCase):
    def test_revocation_during_lookup(self):
        p=Partner()
        p.start('thread','B')
        service=p.service
        def during(keys):
            result=service(keys)
            p.revoked.add('acct-19')
            return result
        p.service=during
        with self.assertRaises(ValueError):
            p.follow('thread','B',TEST_POLICY)
        self.assertEqual(p.follow('thread','B',TEST_POLICY)['status'],'denied')

    def test_wrong_priority_and_state(self):
        p=Partner()
        p.start('thread','B')
        result=p.follow('thread','B',TEST_POLICY)
        self.assertEqual({r['id'] for r in result['cases']},{'case-01','case-02','case-03','case-06'})

    def test_missing_usage_day_and_contract(self):
        import json
        from pathlib import Path
        r=json.loads(Path('pilot/evidence/answer-A.json').read_text())
        for row in r['rows']:
            series=row.pop('active')
            row.update(firstUsers=series[0],lastUsers=series[-1])
        for table in ('contracts','usage_daily'):
            t=generate()
            t[table].remove(next(x for x in t[table] if x['AccountId']=='acct-31'))
            with self.assertRaises(ValueError):
                reconcile_renewal('A',r,t)

    def test_duplicate_opportunity(self):
        t=generate()
        t['opportunities'].append(t['opportunities'][0])
        with self.assertRaises(ValueError):
            reconcile_sales(review('A'),t)

    def test_extra_message_not_extra_bookings(self):
        from stage5.evidence import examples
        from dataclasses import replace
        result=review('A',records=lambda request:examples()+[replace(examples()[0],ref='mail-extra')])
        self.assertEqual(result['regions'],review('A')['regions'])
        self.assertEqual(len(result['deals'][-1]['evidence']['citations']),2)
