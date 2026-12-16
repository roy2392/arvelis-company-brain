import json
import time
import unittest
from copy import deepcopy
from unittest.mock import patch,Mock
from stage6.foundry import HERE,verify
from stage6.policy import plan,resolve,cited
from stage6.cloud import digest_call,confirm,Cloud
from stage6.verify import verify_traces

def read(name):
    return json.loads((HERE/name).read_text())


class AgentTests(unittest.TestCase):
    def test_definition(self):
        agent=read('agent.json')
        self.assertEqual(verify(agent),agent)
        for change in [lambda a:a['tools'][0]['configs'][2].update(enabled=True),
                       lambda a:a['tools'][0]['default_config'].update(enabled=True),
                       lambda a:a['tools'].append({'type':'web_search'}),
                       lambda a:a.update(skills=['other']),
                       lambda a:a.update(model='other')]:
            edit=deepcopy(agent)
            change(edit['definition'])
            with self.assertRaises(ValueError):
                verify(edit)

    def test_unknown_skill_and_overrides(self):
        for arg in ['{}','{"skill":"bookings"}','{"skill":"renewal-risk","user":"A"}',
                    '{"skill":"renewal-risk","url":"https://example.invalid"}',
                    '{"skill":"bookings","skill":"renewal-risk"}','{"skill":"shell"}']:
            with self.assertRaises(ValueError):
                plan('renewal',arg)

    def test_unapproved_version(self):
        for tweak in [{'status':'withdrawn'},{'version':2},{'tool':'shell'}]:
            changed=read('skills.json')
            changed['renewal-risk'].update(tweak)
            with patch('pathlib.Path.read_bytes',return_value=json.dumps(changed).encode()),self.assertRaises(ValueError):
                plan('renewal','{"skill":"renewal-risk"}')
        with patch('pathlib.Path.read_bytes',side_effect=FileNotFoundError),self.assertRaises(FileNotFoundError):
            plan('renewal','{"skill":"renewal-risk"}')

    def test_ontology_drift(self):
        with patch('stage6.policy.check_model',return_value={'sha256':'new'}),self.assertRaises(ValueError):
            resolve(read('skills.json')['renewal-risk'])

    def test_ambiguous_call_blocked(self):
        call=dict(type='function_call',name='lookup_pilot',call_id='example')
        note=dict(type='message',role='assistant')
        self.assertEqual(digest_call(dict(status='completed',output=[note,call])),call)
        for items in [[call,call],[note],[call,dict(type='web_search')],[dict(call,name='shell')]]:
            with self.assertRaises(ValueError):
                digest_call(dict(status='completed',output=items))

    def test_modified_answer_rejected(self):
        response=dict(status='completed',output=[dict(type='message',content=[dict(type='output_text',text='USD 9')])])
        with self.assertRaises(ValueError):
            confirm(response,'USD 9 [ref]')

    def test_expired_session(self):
        with patch('stage6.cloud.session',return_value={'start':time.time()-1801}),self.assertRaises(ValueError):
            Cloud()

    def test_request_budget(self):
        c=Cloud.__new__(Cloud)
        c.state={'requests':[{}]*6,'start':time.time()}
        with patch('stage6.cloud.api') as api,self.assertRaises(ValueError):
            c.respond('A','renewal')
        api.assert_not_called()

    def test_audit(self):
        data=read('results.json')
        spans=read('traces.json')
        verify_traces(data,spans)
        next(s for s in spans if s['operation']=='policy.deny')['operation']='source.renewals'
        with self.assertRaises(ValueError):
            verify_traces(data,spans)

    def test_trace_allowlist(self):
        spans=read('traces.json')
        spans[0]['attributes']['input']='hidden'
        with self.assertRaises(ValueError):
            verify_traces(read('results.json'),spans)
