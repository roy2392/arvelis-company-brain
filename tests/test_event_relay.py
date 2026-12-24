import copy
import datetime as dt
import hashlib
import hmac
import json
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'integrations/event-relay'))
import relay_core as core
import pollers

NOW = '2026-11-25T12:00:00Z'
REPO = 'roy2392/arvelis-company-brain'
OID = '11111111-2222-3333-4444-555555555555'


class RelayContractTests(unittest.TestCase):
    def github(self):
        return {'repository': {'full_name': REPO}, 'sender': {'login': 'tester'},
                'action': 'opened', 'pull_request': {'number': 123, 'title': 'Real test PR',
                'updated_at': NOW, 'state': 'open', 'head': {'sha':'abc'}, 'base': {'ref':'main'}}}

    def test_official_github_signature_vector(self):
        signature = 'sha256=757107ea0eb2509fc211221cce984b8a37570b6d7586c22c46f4379c8b043e17'
        self.assertTrue(core.verify_signature(b'Hello, World!', signature, "It's a Secret to Everybody"))
        self.assertFalse(core.verify_signature(b'Hello, World?', signature, "It's a Secret to Everybody"))

    def test_missing_or_weak_signature_fails_closed(self):
        for signature in (None, '', 'sha1=abcd', 'sha256=abcd'):
            self.assertFalse(core.verify_signature(b'{}', signature, 'secret'))
        self.assertFalse(core.verify_signature(b'{}', 'sha256='+'a'*64, ''))

    def test_pr_mapping_real_provenance_and_stable_redelivery(self):
        events = core.github_events(self.github(), 'pull_request', 'delivery-123', {REPO})
        self.assertEqual(events, core.github_events(self.github(), 'pull_request', 'delivery-123', {REPO}))
        event = events[0]
        self.assertEqual(event['entity_id'], REPO+'#123')
        self.assertFalse(event['payload']['simulation'])
        self.assertFalse(event['acl']['resolved'])
        self.assertEqual(event['acl']['groups'], [])

    def test_repo_allowlist_and_missing_delivery_rejected(self):
        for repos, delivery in (({'someone/else'}, 'delivery-123'), ({REPO}, '')):
            with self.assertRaises(core.InvalidEvent):
                core.github_events(self.github(), 'pull_request', delivery, repos)

    def test_merge_does_not_claim_closed_pr_was_merged(self):
        body = self.github(); body['action']='closed'
        self.assertEqual(core.github_events(body,'pull_request','delivery-123',{REPO})[0]['operation'], 'closed')
        body['pull_request']['merged']=True
        self.assertEqual(core.github_events(body,'pull_request','delivery-123',{REPO})[0]['operation'], 'merged')

    def test_deleted_branch_is_not_deleted_commit(self):
        body = self.github(); body.update(deleted=True, ref='refs/heads/old', commits=[])
        self.assertEqual(core.github_events(body,'push','delivery-123',{REPO}),[])

    def test_multiple_commits_have_different_event_ids(self):
        body = self.github();body['commits']=[{'id':x,'timestamp':NOW,'message':'message'} for x in ['a','b']]
        events=core.github_events(body,'push','delivery-123',{REPO})
        self.assertEqual(len({e['payload']['event_id'] for e in events}),2)

    def test_acl_requires_real_entra_ids_and_has_no_public_default(self):
        with self.assertRaises(core.InvalidEvent):core.restricted_acl({'groups':['engineering']})
        acl=core.restricted_acl({'users':[OID,OID]})
        self.assertEqual(acl['users'],[OID]);self.assertTrue(acl['resolved'])
        self.assertEqual(acl['visibility'],'restricted')

    def test_payload_size_and_json_shape(self):
        for raw in [b'[]', b'{', b'x'*(core.MAX_BODY_BYTES+1)]:
            with self.assertRaises(core.InvalidEvent):core.json_body(raw)

    def test_source_time_is_preserved_and_timezone_required(self):
        self.assertEqual(core.timestamp('2026-11-25T14:00:00+02:00'),'2026-11-25T12:00:00.000+00:00')
        with self.assertRaises(core.InvalidEvent):core.timestamp('2026-11-25T12:00:00')

    def test_jira_missing_source_time_cannot_become_newer_state(self):
        with self.assertRaises(core.InvalidEvent):core.jira_event({'id':'1','key':'SE-1','fields':{}})

    def test_permission_change_gets_new_id_without_page_version_change(self):
        page={'id':'12','title':'Restricted','spaceId':'ENG','version':{'number':1,'createdAt':NOW}}
        one=core.confluence_event(page,{'users':[OID]})
        revoked=core.confluence_event(page,{})
        self.assertFalse(one['acl']['resolved'])
        self.assertNotEqual(one['payload']['event_id'],revoked['payload']['event_id'])
        self.assertFalse(revoked['acl']['resolved'])

    def test_graph_tombstone_and_content_pointer(self):
        with self.assertRaises(core.InvalidEvent):core.sharepoint_event('drive',{'id':'42','deleted':{}})
        deleted=core.sharepoint_event('drive',{'id':'42','deleted':{}},observed_at=NOW,cursor_identity='cursor')
        self.assertEqual(deleted['operation'],'deleted')
        self.assertEqual(deleted,core.sharepoint_event('drive',{'id':'42','deleted':{}},observed_at=NOW,cursor_identity='cursor'))
        item={'id':'42','name':'file.pdf','lastModifiedDateTime':NOW,'file':{'mimeType':'application/pdf'}}
        event=core.sharepoint_event('drive',item,content_pointer='Files/source/42/file.pdf')
        self.assertEqual(event['payload']['content_pointer'],'Files/source/42/file.pdf')

    def test_dataverse_partial_update_remains_explicit(self):
        event=core.dataverse_event({'PrimaryEntityName':'account','PrimaryEntityId':'a',
            'MessageName':'Update','OperationCreatedOn':NOW,'OrganizationId':'org','CorrelationId':'event',
            'InputParameters':[{'key':'Target','value':{'Attributes':[{'key':'name','value':'Acme'}]}}]})
        self.assertTrue(event['payload']['partial_update'])
        self.assertEqual(event['payload']['attributes'],{'name':'Acme'})

    def test_monitor_fired_and_resolved_are_distinct(self):
        body={'data':{'essentials':{'alertId':'alert','alertRule':'Failure','monitorCondition':'Fired','firedDateTime':NOW}}}
        fired=core.monitor_event(body)
        body['data']['essentials'].update(monitorCondition='Resolved',resolvedDateTime=NOW)
        resolved=core.monitor_event(body)
        self.assertNotEqual(fired['payload']['event_id'],resolved['payload']['event_id'])


class PollingTests(unittest.TestCase):
    def issue(self,key):return {'id':key,'key':key,'fields':{'updated':NOW,'summary':'test'}}

    def test_jira_pages_and_overlap(self):
        calls=[];emitted=[]
        def fetch(path,params):
            calls.append(params)
            return {'issues':[self.issue('SE-'+str(params['startAt']))], 'total':2}
        now=dt.datetime(2026,11,25,12,5,tzinfo=dt.timezone.utc)
        result=pollers.poll_jira({'watermark':'2026-11-25T12:00:00+00:00'},fetch,emitted.extend,now,'SE')
        self.assertEqual(len(emitted),2)
        self.assertIn('11:58',calls[0]['jql'])
        self.assertEqual(result['watermark'],now.isoformat())

    def test_jira_emit_failure_does_not_mutate_checkpoint(self):
        state={'watermark':'2026-11-25T12:00:00+00:00'};before=state.copy()
        def fail(events):raise RuntimeError('Event Hubs unavailable')
        with self.assertRaises(RuntimeError):
            pollers.poll_jira(state,lambda *a:{'issues':[self.issue('SE-1')],'total':1},fail,
                dt.datetime.now(dt.timezone.utc),'SE')
        self.assertEqual(state,before)

    def test_jira_rejects_jql_injection(self):
        with self.assertRaises(ValueError):pollers.poll_jira({},None,None,dt.datetime.now(dt.timezone.utc),'SE OR 1=1')

    def test_graph_does_not_checkpoint_before_all_pages_and_content(self):
        pages=[{'value':[{'id':'a','file':{},'lastModifiedDateTime':NOW}], '@odata.nextLink':'https://graph.microsoft.com/page2'},
               {'value':[{'id':'b','deleted':{}}], '@odata.deltaLink':'https://graph.microsoft.com/delta'}]
        emitted=[];copied=[]
        def copy_file(drive,item):copied.append(item['id']);return 'Files/a'
        result=pollers.poll_sharepoint({},lambda *a:pages.pop(0),emitted.extend,'drive',copy_file,observe=lambda _:NOW)
        self.assertEqual(result,{'delta_link':'https://graph.microsoft.com/delta'})
        self.assertEqual(copied,['a']);self.assertEqual(len(emitted),2)

    def test_graph_partial_response_fails_without_new_cursor(self):
        with self.assertRaises(RuntimeError):pollers.poll_sharepoint({},lambda *a:{'value':[]},lambda e:None,'drive',None)

    def test_confluence_scopes_pages_and_does_not_invent_deletions(self):
        emitted=[]
        page=lambda ident,space:{'id':ident,'spaceId':space,'version':{'number':1,'createdAt':NOW}}
        result=pollers.poll_confluence({},lambda *a:{'results':[page('1','ENG'),page('2','SECRET')]},emitted.extend,{'ENG'})
        self.assertEqual(len(emitted),1);self.assertEqual(result['page_count'],1)
        self.assertEqual(emitted[0]['operation'],'updated')


if __name__=='__main__':unittest.main()
