"""Offline release regressions using synthetic inputs only."""
import unittest
from unittest.mock import patch
from .release import evaluate, CASES, DENY, fixture, TEST_AGENT, lab_definition
from .rollout import validate_approval
from .. import play_agent as pa

class ReferenceTests(unittest.TestCase):
    def rows(self):
        for c in CASES:
            prompt,w=fixture(c,True)
            text=('{customer}\n{reason}\n{reference}\n[Renewal review]({url})'.format(**w)
                  if w else DENY)
            yield dict(agent=TEST_AGENT,conversation=c,case=c,prompt=prompt,heldOut=True,
                       skillLoads=1,passed=True,answer=text,usage={},start=1,end=10)

    def test_required_pair(self):
        rows=list(self.rows())
        self.assertEqual(evaluate(rows)['passed'],6)
        with self.assertRaises(ValueError): evaluate(rows[:-1])
        rows[-1]['conversation']=rows[0]['conversation']
        with self.assertRaises(ValueError): evaluate(rows)

    def test_original_missing_reference_rule(self):
        rows=list(self.rows())
        rows[-1]['answer']='I will check the note.'
        with self.assertRaises(ValueError):evaluate(rows)
        rows[-1]['passed']=False
        self.assertEqual(evaluate(rows)['passed'],5)

    def test_duplicate_reference_label_fails(self):
        rows=list(self.rows())
        rows[0]['answer']=rows[0]['answer'].replace('[Renewal review]', '[HOLD00000003]')
        rows[0]['passed']=False
        self.assertEqual(evaluate(rows)['passed'],5)

    def test_no_lab_input_or_extra_tools_in_seller_agent(self):
        with patch.object(pa,'paths',return_value=['/pilot/read']):
            for alias in pa.ALIASES:
                old,new=pa.native(alias),pa.promoted(alias)
                for k in ('harness','model','tools'):
                    self.assertEqual(new[k],old[k])
                self.assertEqual(new['skills'],[dict(type='skill_reference',name=pa.SKILL,version='2')])
                self.assertNotIn('fixture',new['instructions'])
            self.assertEqual(len(lab_definition()['tools']),1)

    def test_scoped_approval(self):
        with patch.object(pa,'paths',return_value=['/pilot/read']):
            request=dict(type='mcp_approval_request',name='workiq___fetch',server_label='managed_tools',
                         arguments='{"entityUrls":["/pilot/read"]}')
            validate_approval(request)
            for bad in ('{"entityUrls":["/other"]}','{"entityUrls":["/pilot/read"],"extra":true}'):
                with self.assertRaises(ValueError):validate_approval(dict(request,arguments=bad))
