"""Azure Functions v2 entry points for the shared event backbone."""
import datetime as dt
import hmac
import json
import logging
import os
from urllib.parse import urljoin

import azure.functions as func

from relay_core import (InvalidEvent, MAX_BODY_BYTES, json_body, verify_signature,
    github_events, jira_event, confluence_event, dataverse_event, monitor_event)
from cloud_io import secret, publish, checkpoint, safe_json, era_token, observe_delta
from pollers import poll_jira, poll_confluence, poll_sharepoint

app = func.FunctionApp()


def mappings(source):
    # Configuration maps exact source entities to approved Entra principals.
    return json.loads(os.environ.get('SOURCE_ACL_MAP', '{}')).get(source, {})


def receipt(events):
    publish(events)
    return func.HttpResponse(json.dumps({'accepted': len(events),
        'event_ids': [e['payload']['event_id'] for e in events]}), status_code=202, mimetype='application/json')


@app.route(route='health', methods=['GET'], auth_level=func.AuthLevel.ANONYMOUS)
def health(req):
    return func.HttpResponse(json.dumps({'status':'ok','schema':'brain-event/v1'}), mimetype='application/json')


@app.route(route='github', methods=['POST'], auth_level=func.AuthLevel.ANONYMOUS)
def github(req):
    raw = req.get_body()
    if len(raw) > MAX_BODY_BYTES:
        return func.HttpResponse('Payload too large', status_code=413)
    try:
        if not verify_signature(raw, req.headers.get('X-Hub-Signature-256'), secret('github-webhook-secret')):
            return func.HttpResponse('Unauthorized', status_code=401)
        events = github_events(json_body(raw), req.headers.get('X-GitHub-Event'),
            req.headers.get('X-GitHub-Delivery'),
            set(json.loads(os.environ['GITHUB_REPOSITORIES'])), mappings('github'))
        return receipt(events)
    except (InvalidEvent, KeyError, ValueError):
        return func.HttpResponse('Invalid event', status_code=400)
    except Exception as error:
        logging.error('GitHub intake failed: %s', type(error).__name__)
        return func.HttpResponse('Temporary intake failure; redeliver', status_code=503)


@app.route(route='dataverse', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
def dataverse(req):
    try:
        body = json_body(req.get_body())
        expected = os.environ.get('DATAVERSE_ORGANIZATION_ID')
        if not expected or body.get('OrganizationId','').lower() != expected.lower():
            return func.HttpResponse('Organization not configured', status_code=403)
        event = dataverse_event(body, mappings('dynamics365').get(body.get('PrimaryEntityId')))
        return receipt([event])
    except (InvalidEvent, KeyError, ValueError):
        return func.HttpResponse('Invalid event', status_code=400)
    except Exception as error:
        logging.error('Dataverse intake failed: %s', type(error).__name__)
        return func.HttpResponse('Temporary intake failure', status_code=503)


@app.route(route='azure-monitor', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
def azure_monitor(req):
    try:
        body = json_body(req.get_body())
        # Endpoint is protected by a function-specific key configured in the action group.
        event = monitor_event(body, mappings('azure_monitor').get('alerts'))
        targets = event['payload'].get('targets') or []
        allowed = os.environ.get('AZURE_MONITOR_RESOURCE_PREFIX', '').lower()
        if not allowed or not targets or any(not x.lower().startswith(allowed + '/') for x in targets):
            return func.HttpResponse('Alert target is outside configured scope', status_code=403)
        return receipt([event])
    except (InvalidEvent, KeyError, ValueError):
        return func.HttpResponse('Invalid event', status_code=400)
    except Exception as error:
        logging.error('Monitor intake failed: %s', type(error).__name__)
        return func.HttpResponse('Temporary intake failure', status_code=503)


@app.route(route='jira', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
def jira_webhook(req):
    try:
        body=json_body(req.get_body());issue=body['issue']
        expected=os.environ.get('JIRA_PROJECT_KEY')
        if not expected or issue.get('fields',{}).get('project',{}).get('key')!=expected:
            return func.HttpResponse('Project not configured',status_code=403)
        kind=body.get('webhookEvent','')
        allowed={'jira:issue_created':'created','jira:issue_updated':'updated','jira:issue_deleted':'deleted'}
        if kind not in allowed:return func.HttpResponse('Unsupported event',status_code=400)
        if kind=='jira:issue_deleted':
            from relay_core import timestamp
            if not body.get('timestamp'):raise InvalidEvent('Deletion time is required')
            issue={**issue,'fields':{**issue.get('fields',{}),'updated':timestamp(body['timestamp'])}}
        return receipt([jira_event(issue,mappings('jira').get(issue['key']),allowed[kind])])
    except (InvalidEvent,ValueError,KeyError):return func.HttpResponse('Invalid event',status_code=400)
    except Exception as error:
        logging.error('Jira intake failed: %s',type(error).__name__)
        return func.HttpResponse('Temporary intake failure',status_code=503)


@app.route(route='confluence', methods=['POST'], auth_level=func.AuthLevel.FUNCTION)
def confluence_webhook(req):
    try:
        body=json_body(req.get_body());page=body['page']
        allowed_spaces=set(json.loads(os.environ.get('CONFLUENCE_SPACE_IDS','[]')))
        space=str(page.get('spaceId') or page.get('space',{}).get('id') or '')
        if space not in allowed_spaces:return func.HttpResponse('Space not configured',status_code=403)
        kinds={'page_created':'created','page_updated':'updated','page_removed':'deleted',
               'page_restrictions_updated':'permissions_changed','content_permissions_updated':'permissions_changed'}
        operation=kinds.get(body.get('event'))
        if not operation:return func.HttpResponse('Unsupported event',status_code=400)
        observed=body.get('timestamp') if operation in ('deleted','permissions_changed') else None
        if operation in ('deleted','permissions_changed') and not observed:
            raise InvalidEvent('Permission/deletion event timestamp is required')
        # A permission-change notification is invalidation, not an assertion of new grants.
        acl={} if operation=='permissions_changed' else mappings('confluence').get(str(page['id']))
        return receipt([confluence_event({**page,'spaceId':space},acl,operation,observed)])
    except (InvalidEvent,ValueError,KeyError):return func.HttpResponse('Invalid event',status_code=400)
    except Exception as error:
        logging.error('Confluence intake failed: %s',type(error).__name__)
        return func.HttpResponse('Temporary intake failure',status_code=503)


@app.timer_trigger(schedule='0 * * * * *', arg_name='timer', run_on_startup=False, use_monitor=True)
def poll_era(timer):
    if os.environ.get('ERA_POLLING_ENABLED') != 'true':
        return
    origin = os.environ.get('ERA_ORIGIN', 'https://jira-confluence-mcp.era.eon.io')
    if origin != 'https://jira-confluence-mcp.era.eon.io':
        raise ValueError('Unexpected Era source origin')
    bearer = era_token()
    for name in ('jira', 'confluence'):
        enabled = os.environ.get('JIRA_PROJECT_KEY') if name == 'jira' else os.environ.get('CONFLUENCE_SPACE_IDS')
        if not enabled:
            continue
        with checkpoint(name) as (state, commit, renew):
            def fetch(path, params):
                renew()
                return safe_json(urljoin(origin, path), bearer, origin, params)
            if name == 'jira':
                new_state = poll_jira(state, fetch, publish, dt.datetime.now(dt.timezone.utc),
                    enabled, mappings('jira'))
            else:
                new_state = poll_confluence(state, fetch, publish, set(json.loads(enabled)), mappings('confluence'))
            commit(new_state)


@app.route(route='sharepoint', methods=['POST'], auth_level=func.AuthLevel.ANONYMOUS)
def sharepoint_notifications(req):
    validation = req.params.get('validationToken')
    if validation is not None:
        if len(validation)>4096:return func.HttpResponse('Invalid token',status_code=400)
        return func.HttpResponse(validation,status_code=200,mimetype='text/plain')
    try:
        if os.environ.get('SHAREPOINT_POLLING_ENABLED')!='true':
            return func.HttpResponse('SharePoint source is not configured',status_code=503)
        body=json_body(req.get_body()); values=body.get('value')
        if not isinstance(values,list) or not values or len(values)>1000:
            return func.HttpResponse('Invalid notification batch',status_code=400)
        state=secret('graph-client-state')
        subscription=os.environ['GRAPH_SUBSCRIPTION_ID']
        for item in values:
            if item.get('subscriptionId')!=subscription or not hmac.compare_digest(str(item.get('clientState','')),state):
                return func.HttpResponse('Unauthorized',status_code=401)
        # The durable timer consumes Graph delta each minute even if a notification is lost.
        # Notification payloads are hints, never trusted document data or ACLs.
        return func.HttpResponse('Accepted',status_code=202)
    except (InvalidEvent,ValueError):
        return func.HttpResponse('Invalid notification',status_code=400)
    except Exception as error:
        logging.error('Graph notification failed: %s',type(error).__name__)
        return func.HttpResponse('Notification processing unavailable',status_code=503)


@app.timer_trigger(schedule='30 * * * * *',arg_name='timer',run_on_startup=False,use_monitor=True)
def poll_graph(timer):
    if os.environ.get('SHAREPOINT_POLLING_ENABLED')!='true':return
    # A source flag is not an access-control implementation. No files may be copied
    # until a separately secured destination and source permission resolver exist.
    raise RuntimeError('SharePoint content activation requires verified destination access enforcement')


def _poll_graph_after_security_implementation():
    """Unregistered integration path; activate only with destination enforcement."""
    from sharepoint_io import fetch_graph,copy_to_onelake,renew_subscription
    with checkpoint('sharepoint') as (state,commit,renew):
        def fetch(path,params):
            renew();return fetch_graph(path,params)
        new_state=poll_sharepoint(state,fetch,publish,os.environ['SHAREPOINT_DRIVE_ID'],
            copy_to_onelake,mappings('sharepoint'),observe_delta)
        now=dt.datetime.now(dt.timezone.utc)
        renewed=state.get('subscription_renewed_at')
        if not renewed or now-dt.datetime.fromisoformat(renewed)>dt.timedelta(hours=12):
            renew_subscription(os.environ['GRAPH_SUBSCRIPTION_ID'],(now+dt.timedelta(days=2)).isoformat())
            new_state['subscription_renewed_at']=now.isoformat()
        else:new_state['subscription_renewed_at']=renewed
        commit(new_state)
