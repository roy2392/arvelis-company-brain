import hashlib
import hmac
import json
import os
from pathlib import Path
import sys
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import azure.functions as func
import function_app as app
import cloud_io
import sharepoint_io
from azure.core.exceptions import ResourceExistsError


def request(route,body,headers=None,params=None):
    return func.HttpRequest('POST','https://example.test/api/'+route,
        headers=headers or {},params=params or {},body=body)


class RuntimeTests(unittest.TestCase):
    @patch.dict(os.environ,{'GITHUB_REPOSITORIES':'["roy2392/arvelis-company-brain"]'})
    @patch.object(app,'secret',return_value='test-secret')
    @patch.object(app,'publish')
    def test_unsigned_never_publishes(self,publish,secret):
        self.assertEqual(app.github(request('github',b'{}')).status_code,401)
        publish.assert_not_called()

    @patch.dict(os.environ,{'GITHUB_REPOSITORIES':'["roy2392/arvelis-company-brain"]'})
    @patch.object(app,'secret',return_value='test-secret')
    @patch.object(app,'publish')
    def test_signed_real_delivery_and_transient_failure(self,publish,secret):
        raw=json.dumps({'repository':{'full_name':'roy2392/arvelis-company-brain'},'action':'opened',
            'issue':{'number':12,'title':'Issue','updated_at':'2026-11-25T12:00:00Z','state':'open'}}).encode()
        headers={'X-Hub-Signature-256':'sha256='+hmac.new(b'test-secret',raw,hashlib.sha256).hexdigest(),
                 'X-GitHub-Delivery':'delivery-123','X-GitHub-Event':'issues'}
        r=app.github(request('github',raw,headers));self.assertEqual(r.status_code,202)
        self.assertFalse(publish.call_args.args[0][0]['payload']['simulation'])
        publish.side_effect=RuntimeError('test storage failure')
        self.assertEqual(app.github(request('github',raw,headers)).status_code,503)

    def test_large_webhook_rejected_before_secret_access(self):
        with patch.object(app,'secret') as secret:
            self.assertEqual(app.github(request('github',b'x'*900001)).status_code,413)
            secret.assert_not_called()

    def test_graph_validation_is_plain_text(self):
        r=app.sharepoint_notifications(request('sharepoint',b'',params={'validationToken':'test-token'}))
        self.assertEqual(r.status_code,200);self.assertEqual(r.mimetype,'text/plain')
        self.assertEqual(r.get_body(),b'test-token')

    @patch.dict(os.environ,{'SHAREPOINT_POLLING_ENABLED':'true','GRAPH_SUBSCRIPTION_ID':'subscription'})
    @patch.object(app,'secret',return_value='state-secret')
    def test_graph_checks_entire_notification_batch(self,secret):
        body={'value':[{'subscriptionId':'subscription','clientState':'state-secret'},
                       {'subscriptionId':'subscription','clientState':'wrong'}]}
        self.assertEqual(app.sharepoint_notifications(request('sharepoint',json.dumps(body).encode())).status_code,401)

    def test_graph_disabled_source_not_acknowledged(self):
        with patch.dict(os.environ,{'SHAREPOINT_POLLING_ENABLED':'false'}):
            self.assertEqual(app.sharepoint_notifications(request('sharepoint',b'{}')).status_code,503)

    @patch.dict(os.environ,{'SHAREPOINT_POLLING_ENABLED':'true'})
    @patch.object(app,'checkpoint')
    def test_graph_flag_cannot_bypass_missing_destination_enforcement(self,checkpoint):
        with self.assertRaises(RuntimeError):app.poll_graph(None)
        checkpoint.assert_not_called()

    @patch.object(cloud_io,'blob_service')
    def test_replayed_delta_page_reuses_persisted_observation(self,service):
        blob=service.return_value.get_blob_client.return_value
        blob.upload_blob.side_effect=ResourceExistsError('already observed')
        blob.download_blob.return_value.readall.return_value=b'{"observed_at":"2026-11-01T00:00:00+00:00"}'
        self.assertEqual(cloud_io.observe_delta('opaque-delta-cursor'),'2026-11-01T00:00:00+00:00')
        self.assertFalse(blob.upload_blob.call_args.kwargs['overwrite'])

    @patch.object(cloud_io.requests,'request')
    def test_cross_origin_pagination_rejected_before_bearer_sent(self,request_mock):
        for url in ['https://evil.example/page','http://graph.microsoft.com/page','https://user@graph.microsoft.com/page']:
            with self.assertRaises(ValueError):cloud_io.safe_json(url,'test-token','https://graph.microsoft.com')
        request_mock.assert_not_called()

    @patch.object(cloud_io.requests,'request')
    def test_redirects_are_not_followed(self,request_mock):
        request_mock.return_value.status_code=302
        with self.assertRaises(RuntimeError):cloud_io.safe_json('https://graph.microsoft.com/page','test-token','https://graph.microsoft.com')
        self.assertFalse(request_mock.call_args.kwargs['allow_redirects'])

    def test_versioned_content_path_and_path_traversal(self):
        item={'id':'item','name':'a file.pdf','eTag':'v1'}
        path=sharepoint_io.file_path('drive',item)
        self.assertIn('a%20file.pdf',path)
        self.assertNotEqual(path,sharepoint_io.file_path('drive',{**item,'eTag':'v2'}))
        for name in ['../secret','..','folder/file']:
            with self.assertRaises(ValueError):sharepoint_io.file_path('drive',{**item,'name':name})

    @patch.dict(os.environ,{'DATAVERSE_ORGANIZATION_ID':'expected'})
    @patch.object(app,'publish')
    def test_dataverse_organization_scope(self,publish):
        r=app.dataverse(request('dataverse',json.dumps({'OrganizationId':'other'}).encode()))
        self.assertEqual(r.status_code,403);publish.assert_not_called()

    @patch.dict(os.environ,{'AZURE_MONITOR_RESOURCE_PREFIX':'/subscriptions/test/resourceGroups/allowed'})
    @patch.object(app,'publish')
    def test_monitor_rejects_other_resource_groups(self,publish):
        body={'data':{'essentials':{'alertId':'alert','monitorCondition':'Fired','firedDateTime':'2026-11-25T12:00:00Z',
            'alertTargetIDs':['/subscriptions/test/resourceGroups/other/providers/Microsoft.Web/sites/app']}}}
        self.assertEqual(app.azure_monitor(request('azure-monitor',json.dumps(body).encode())).status_code,403)
        publish.assert_not_called()

    def test_function_indexing(self):
        functions=app.app.get_functions()
        self.assertEqual(len(functions),9)

    @patch.dict(os.environ,{'JIRA_PROJECT_KEY':'ARV'})
    @patch.object(app,'publish')
    def test_jira_deletion_uses_event_time_and_rejects_other_project(self,publish):
        body={'webhookEvent':'jira:issue_deleted','timestamp':1795608000000,
              'issue':{'id':'1','key':'ARV-1','fields':{'project':{'key':'ARV'},
                       'updated':'2026-11-01T00:00:00Z'}}}
        self.assertEqual(app.jira_webhook(request('jira',json.dumps(body).encode())).status_code,202)
        event=publish.call_args.args[0][0]
        self.assertEqual(event['operation'],'deleted')
        self.assertEqual(event['occurred_at'],'2026-11-25T12:00:00.000+00:00')
        publish.reset_mock()
        body['issue']['fields']['project']['key']='OTHER'
        self.assertEqual(app.jira_webhook(request('jira',json.dumps(body).encode())).status_code,403)
        publish.assert_not_called()

    @patch.dict(os.environ,{'CONFLUENCE_SPACE_IDS':'["10"]',
        'SOURCE_ACL_MAP':'{"confluence":{"20":{"users":["11111111-1111-1111-1111-111111111111"]}}}'})
    @patch.object(app,'publish')
    def test_confluence_permission_notification_invalidates_cached_grants(self,publish):
        body={'event':'page_restrictions_updated','timestamp':'2026-11-25T12:00:00Z',
              'page':{'id':'20','spaceId':'10','version':{'number':3,'createdAt':'2026-11-01T00:00:00Z'}}}
        self.assertEqual(app.confluence_webhook(request('confluence',json.dumps(body).encode())).status_code,202)
        event=publish.call_args.args[0][0]
        self.assertFalse(event['acl']['resolved'])
        self.assertEqual(event['acl']['users'],[])
        self.assertEqual(event['occurred_at'],'2026-11-25T12:00:00.000+00:00')
        body.pop('timestamp');publish.reset_mock()
        self.assertEqual(app.confluence_webhook(request('confluence',json.dumps(body).encode())).status_code,400)
        publish.assert_not_called()


if __name__=='__main__':unittest.main()
