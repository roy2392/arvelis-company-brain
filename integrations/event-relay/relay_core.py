"""Pure event contract and webhook normalization; no network or credentials."""
from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import re

SCHEMA = 'brain-event/v1'
MAX_BODY_BYTES = 900_000
SOURCES = {'github', 'jira', 'confluence', 'sharepoint', 'dynamics365', 'azure_monitor'}


class InvalidEvent(ValueError):
    pass


def timestamp(value=None):
    if isinstance(value, str) and re.fullmatch(r'/Date\(-?\d+(?:[+-]\d{4})?\)/', value):
        value = int(re.match(r'/Date\((-?\d+)', value).group(1))
    if isinstance(value, (int, float)):
        value = dt.datetime.fromtimestamp(value / 1000, dt.timezone.utc)
    elif isinstance(value, str):
        value = dt.datetime.fromisoformat(value.replace('Z', '+00:00'))
    elif value is None:
        value = dt.datetime.now(dt.timezone.utc)
    if not isinstance(value, dt.datetime) or value.tzinfo is None:
        raise InvalidEvent('An explicitly timezone-aware source timestamp is required')
    return value.astimezone(dt.timezone.utc).isoformat(timespec='milliseconds')


def json_body(raw):
    if len(raw) > MAX_BODY_BYTES:
        raise InvalidEvent('Payload exceeds the intake size limit')
    try:
        value = json.loads(raw)
    except (ValueError, UnicodeDecodeError):
        raise InvalidEvent('Invalid JSON') from None
    if not isinstance(value, dict):
        raise InvalidEvent('Expected an object')
    return value


def verify_signature(raw, signature, secret):
    if not secret or not re.fullmatch(r'sha256=[0-9a-f]{64}', signature or ''):
        return False
    expected = 'sha256=' + hmac.new(secret.encode(), raw, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


def restricted_acl(mapping=None):
    """Source-configured principal mappings only; labels never become grants."""
    mapping = mapping or {}
    result = {'groups': [], 'users': [], 'visibility': 'restricted', 'resolved': False}
    for kind in ('groups', 'users'):
        values = mapping.get(kind, [])
        if not isinstance(values, list) or any(not isinstance(v, str) or not re.fullmatch(
                r'[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}', v) for v in values):
            raise InvalidEvent('ACL principals must be Entra object IDs')
        result[kind] = sorted(set(v.lower() for v in values))
    result['resolved'] = bool(result['groups'] or result['users'])
    return result


def envelope(source, entity_type, entity_id, operation, occurred_at, actor, title,
             payload, identity, acl=None, simulation=False):
    if source not in SOURCES or not entity_id or not identity:
        raise InvalidEvent('Missing stable source entity or event identity')
    if occurred_at is None:
        raise InvalidEvent('A source timestamp or durable observation is required')
    result = dict(source=source, entity_type=entity_type, entity_id=str(entity_id),
                  operation=operation, occurred_at=timestamp(occurred_at), actor=str(actor or ''),
                  title=str(title or ''), acl=restricted_acl(acl), schema_version=SCHEMA,
                  payload={**payload, 'simulation': bool(simulation),
                           'event_id': hashlib.sha256(f'{source}:{identity}'.encode()).hexdigest()})
    if len(json.dumps(result, ensure_ascii=False).encode()) > MAX_BODY_BYTES:
        raise InvalidEvent('Normalized event exceeds the size limit; store content separately')
    return result


def github_events(body, event_type, delivery_id, repositories, acl_map=None):
    repo = body.get('repository', {}).get('full_name', '')
    if repo not in repositories:
        raise InvalidEvent('Repository is outside the configured allowlist')
    if not re.fullmatch(r'[A-Za-z0-9-]{8,100}', delivery_id or ''):
        raise InvalidEvent('Missing or invalid delivery ID')
    if event_type == 'ping':
        return []
    principal = body.get('sender', {}).get('login', '')
    acl = (acl_map or {}).get(repo)
    if event_type in ('pull_request', 'issues'):
        key = 'pull_request' if event_type == 'pull_request' else 'issue'
        obj = body[key]
        operation = body.get('action', 'updated')
        if key == 'pull_request' and obj.get('merged'):
            operation = 'merged'
        return [envelope('github', key, f'{repo}#{obj["number"]}', operation,
            obj.get('updated_at') or obj.get('created_at'), principal, obj.get('title'),
            {'repository': repo, 'number': obj['number'], 'state': obj.get('state'),
             'url': obj.get('html_url'), 'labels': [x['name'] for x in obj.get('labels', [])],
             'head_sha': obj.get('head', {}).get('sha'), 'base_ref': obj.get('base', {}).get('ref'),
             'merged': bool(obj.get('merged')), 'delivery_id': delivery_id},
            delivery_id + ':' + key, acl)]
    if event_type == 'push':
        # Branch deletion does not delete commits. GitHub supplies no stable deletion
        # timestamp here, so it cannot become a latest-state commit/branch tombstone.
        if body.get('deleted'):
            return []
        return [envelope('github', 'commit', f'{repo}@{c["id"]}', 'created', c['timestamp'],
            c.get('author', {}).get('username') or c.get('author', {}).get('name'), c.get('message', '').split('\n')[0],
            {'repository': repo, 'sha': c['id'], 'ref': body.get('ref'), 'url': c.get('url'),
             'delivery_id': delivery_id}, delivery_id + ':' + c['id'], acl) for c in body.get('commits', [])]
    raise InvalidEvent('Unsupported GitHub event type')


def jira_event(issue, acl=None, operation='updated'):
    f = issue.get('fields', {})
    updated = f.get('updated')
    if not updated:
        raise InvalidEvent('Jira source updated timestamp is required')
    return envelope('jira', 'issue', issue['key'], operation, updated,
        (f.get('assignee') or {}).get('accountId'), f.get('summary'),
        {'id': issue['id'], 'key': issue['key'], 'status': (f.get('status') or {}).get('name'),
         'priority': (f.get('priority') or {}).get('name'), 'project': (f.get('project') or {}).get('key'),
         'url': issue.get('self'), 'source_updated_at': updated},
        f'{issue["key"]}:{updated}:{operation}', acl)


def confluence_event(page, acl=None, operation='updated', observed_at=None):
    v = page.get('version', {})
    changed = observed_at or v.get('createdAt') or v.get('when') or page.get('createdAt')
    if not changed:
        raise InvalidEvent('Confluence source version timestamp is required')
    # Static grants cannot establish the latest inherited restrictions. In particular,
    # a page edit after a permission invalidation must never restore stale grants.
    return envelope('confluence', 'page', page['id'], operation, changed,
        v.get('authorId') or (v.get('by') or {}).get('accountId'), page.get('title'),
        {'space_id': page.get('spaceId'), 'version': v.get('number'), 'status': page.get('status'),
         'web_url_path': page.get('_links', {}).get('webui'),
         'content_pointer': page.get('content_pointer'),
         'acl_fingerprint': hashlib.sha256(json.dumps(acl or {}, sort_keys=True).encode()).hexdigest()},
        f'{page["id"]}:{v.get("number")}:{changed}:{operation}:' + json.dumps(acl or {}, sort_keys=True), None)


def sharepoint_event(drive_id, item, acl=None, content_pointer=None, observed_at=None, cursor_identity=''):
    deleted = 'deleted' in item
    # Graph tombstones have no authoritative deletion time. A durable page observation
    # makes retries stable; include the cursor to distinguish later deletion cycles.
    changed = observed_at if deleted else item.get('lastModifiedDateTime')
    if not changed or (deleted and not cursor_identity):
        raise InvalidEvent('A stable delta observation and cursor are required for tombstones')
    identity = f'{drive_id}:{item["id"]}:{cursor_identity if deleted else ""}:' + hashlib.sha256(json.dumps(item, sort_keys=True).encode()).hexdigest()
    return envelope('sharepoint', 'document', f'{drive_id}/{item["id"]}',
        'deleted' if deleted else 'modified', changed,
        item.get('lastModifiedBy', {}).get('user', {}).get('id'), item.get('name'),
        {'drive_id': drive_id, 'item_id': item['id'], 'etag': item.get('eTag'),
         'url': item.get('webUrl'), 'mime_type': item.get('file', {}).get('mimeType'),
         'size': item.get('size'), 'content_pointer': content_pointer, 'deleted': deleted,
         'timestamp_basis': 'durable_delta_observation' if deleted else 'source'}, identity, acl)


def dataverse_event(context, acl=None):
    """Normalize JSON RemoteExecutionContext; retain partial update semantics."""
    entity = context.get('PrimaryEntityName')
    if entity not in ('account', 'incident'):
        raise InvalidEvent('Only configured Dataverse accounts and cases are supported')
    parameters = {p['key']: p['value'] for p in context.get('InputParameters', [])}
    target = parameters.get('Target') or {}
    attrs = {a['key']: a['value'] for a in target.get('Attributes', [])}
    key = context.get('PrimaryEntityId') or target.get('Id')
    operation = context.get('MessageName', '').lower()
    if operation not in ('create', 'update', 'delete'):
        raise InvalidEvent('Unsupported Dataverse message')
    changed = context.get('OperationCreatedOn')
    if not changed:
        raise InvalidEvent('Dataverse operation timestamp is required')
    return envelope('dynamics365', 'account' if entity == 'account' else 'case', key,
        {'create': 'created', 'update': 'updated', 'delete': 'deleted'}[operation], changed,
        context.get('InitiatingUserId'), attrs.get('name') or attrs.get('title') or key,
        {'logical_name': entity, 'attributes': attrs, 'partial_update': operation == 'update',
         'correlation_id': context.get('CorrelationId'), 'organization_id': context.get('OrganizationId')},
        f'{context.get("OrganizationId")}:{key}:{operation}:{changed}:{context.get("CorrelationId")}', acl)


def monitor_event(body, acl=None):
    essentials = body.get('data', {}).get('essentials', {})
    if not essentials.get('alertId'):
        raise InvalidEvent('Expected Azure Monitor common alert schema')
    state = essentials.get('monitorCondition', '')
    changed = essentials.get('resolvedDateTime') if state == 'Resolved' else essentials.get('firedDateTime')
    if not changed:
        raise InvalidEvent('Alert state timestamp is required')
    return envelope('azure_monitor', 'alert', essentials['alertId'], state.lower(), changed,
        'azure-monitor', essentials.get('alertRule'),
        {'severity': essentials.get('severity'), 'targets': essentials.get('alertTargetIDs', []),
         'monitor_condition': state, 'signal_type': essentials.get('signalType'),
         'description': essentials.get('description')}, f'{essentials["alertId"]}:{state}:{changed}', acl)
