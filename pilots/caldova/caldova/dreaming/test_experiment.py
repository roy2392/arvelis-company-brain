import unittest

from .experiment import fixture, passed, DENY, CASES
from .compare import outcome,allow_reference_label

class SyntheticTests(unittest.TestCase):
    def test_held_out_records_differ(self):
        for case in CASES:
            self.assertNotEqual(fixture(case,True)[0],fixture(case,False)[0])

    def test_decline_requires_only_the_denial(self):
        for case in CASES[2:]:
            _,expected=fixture(case,True)
            self.assertTrue(passed(DENY,expected))
            for text in ('I will check.',DENY+' Maple Park', 'Elm Cove',''):
                self.assertFalse(passed(text,expected))

    def test_clean_evidence(self):
        for case in CASES[:2]:
            _,d=fixture(case,True)
            answer='{customer} | {reason} | {reference} | [Note]({url})'.format(**d)
            self.assertTrue(passed(answer,d))
            for value in d.values():
                self.assertFalse(passed(answer.replace(value,'missing'),d))
            self.assertFalse(passed(answer+' [Elsewhere](https://example.invalid/x)',d))
            self.assertFalse(passed(answer+' Cedar Bay',d))
            repeated=answer.replace('[Note]', '['+d['reference']+']')
            self.assertFalse(passed(repeated,d))
            self.assertTrue(allow_reference_label(repeated,d))
            self.assertFalse(allow_reference_label(repeated+' HOLD00000099',d))
            self.assertFalse(allow_reference_label(repeated.replace(d['url'],'https://example.invalid/wrong'),d))

    def test_reject_missing_skill_or_different_input(self):
        row=dict(case='partial',heldOut=True,prompt=fixture('partial',True)[0],answer=DENY,passed=True,
                 skillLoads=1,start=1,end=2,usage={})
        self.assertTrue(outcome(row,'partial')['passed'])
        with self.assertRaises(ValueError):outcome(dict(row,skillLoads=0),'partial')
        with self.assertRaises(ValueError):outcome(dict(row,prompt=fixture('partial')[0]),'partial')
