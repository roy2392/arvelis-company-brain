"""Bounded source polling with durable cursors and safe replay on failure."""
from __future__ import annotations
import datetime as dt
import json
import os
from urllib.parse import urlencode, urljoin

from relay_core import jira_event, confluence_event, sharepoint_event


def poll_jira(state, fetch, emit, now, project, acl_map=None):
    # Two-minute overlap handles indexing delay and same-timestamp updates.
    # A complete pass is required before advancing the high watermark.
    import re
    if not re.fullmatch(r'[A-Z][A-Z0-9_]*', project):
        raise ValueError('An explicit Jira project key is required')
    start = dt.datetime.fromisoformat(state.get('watermark', (now-dt.timedelta(hours=1)).isoformat()))
    lower = (start-dt.timedelta(minutes=2)).strftime('%Y-%m-%d %H:%M')
    upper = now.strftime('%Y-%m-%d %H:%M')
    jql = f'project = {project} AND updated >= "{lower}" AND updated < "{upper}" ORDER BY updated ASC, key ASC'
    offset = 0
    for _ in range(100):
        page = fetch('/rest/api/3/search', {'jql': jql, 'startAt': offset, 'maxResults': 100})
        issues = page.get('issues', [])
        emit([jira_event(i, (acl_map or {}).get(i['key'])) for i in issues])
        offset += len(issues)
        if offset >= page.get('total', offset) or not issues:
            return {'watermark': now.isoformat()}
    raise RuntimeError('Jira pass exceeded 100 pages; watermark was not advanced')


def poll_confluence(state, fetch, emit, spaces, acl_map=None):
    if not spaces:
        raise ValueError('An explicit Confluence space allowlist is required')
    # Full bounded metadata reconciliation sees ACL-map changes as well as page versions.
    # Never infer removals from an incomplete page listing or a permission-denied response.
    next_url = '/wiki/api/v2/pages?' + urlencode({'limit':100, 'status':'current'})
    count = 0
    for _ in range(100):
        page = fetch(next_url, None)
        selected = [p for p in page.get('results', []) if str(p.get('spaceId')) in spaces]
        emit([confluence_event(p, (acl_map or {}).get(str(p['id']))) for p in selected])
        count += len(selected)
        next_url = page.get('_links', {}).get('next')
        if not next_url:
            return {'last_complete_scan': dt.datetime.now(dt.timezone.utc).isoformat(), 'page_count': count}
    raise RuntimeError('Confluence scan incomplete; checkpoint was not advanced')


def poll_sharepoint(state, fetch, emit, drive_id, copy_content, acl_map=None, observe=None):
    if not drive_id or '/' in drive_id:
        raise ValueError('A Graph drive ID is required')
    next_url = state.get('delta_link') or f'/v1.0/drives/{drive_id}/root/delta'
    for _ in range(100):
        page = fetch(next_url, None)
        observed = observe(next_url) if observe else None
        events = []
        for item in page.get('value', []):
            if 'folder' in item:
                continue
            pointer = None
            if 'deleted' not in item and 'file' in item:
                pointer = copy_content(drive_id, item)
            events.append(sharepoint_event(drive_id, item,
                (acl_map or {}).get(item['id']), pointer, observed, next_url))
        emit(events)
        if page.get('@odata.nextLink'):
            next_url = page['@odata.nextLink']
        elif page.get('@odata.deltaLink'):
            return {'delta_link': page['@odata.deltaLink']}
        else:
            raise RuntimeError('Graph delta response omitted continuation and delta link')
    raise RuntimeError('Graph delta pass incomplete; checkpoint was not advanced')
