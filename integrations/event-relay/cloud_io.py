"""Managed-identity I/O. Tokens and source secrets are never logged."""
from __future__ import annotations

import functools
import datetime as dt
import hashlib
import json
import os
import time
from contextlib import contextmanager
from urllib.parse import urlsplit

import requests
from azure.identity import DefaultAzureCredential
from azure.eventhub import EventHubProducerClient, EventData
from azure.keyvault.secrets import SecretClient
from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceExistsError, ResourceNotFoundError


@functools.lru_cache
def credential():
    return DefaultAzureCredential(exclude_interactive_browser_credential=True)


@functools.lru_cache
def vault():
    return SecretClient(os.environ['KEY_VAULT_URI'], credential())


_secrets = {}


def secret(name):
    cached = _secrets.get(name)
    if cached and cached[0] > time.monotonic():
        return cached[1]
    value = vault().get_secret(name).value
    _secrets[name] = (time.monotonic() + 300, value)
    return value


def publish(events):
    if not events:
        return
    # At-least-once transport; deterministic event IDs support downstream dedup.
    with EventHubProducerClient(fully_qualified_namespace=os.environ['EVENTHUB_NAMESPACE'],
            eventhub_name=os.environ.get('EVENTHUB_NAME', 'brain-events'),
            credential=credential(), auth_timeout=15, retry_total=2) as producer:
        batch = producer.create_batch()
        for event in events:
            message = EventData(json.dumps(event, ensure_ascii=False))
            message.content_type = 'application/json'
            try:
                batch.add(message)
            except ValueError:
                producer.send_batch(batch)
                batch = producer.create_batch()
                batch.add(message)
        if len(batch):
            producer.send_batch(batch)


@functools.lru_cache
def blob_service():
    return BlobServiceClient(os.environ['STATE_STORAGE_URL'], credential=credential())


def observe_delta(cursor):
    """Persist before emitting: a failed page replay must retain its first observation."""
    name='observations/'+hashlib.sha256(cursor.encode()).hexdigest()+'.json'
    blob=blob_service().get_blob_client('relay-state',name)
    try:
        blob.upload_blob(json.dumps({'observed_at':dt.datetime.now(dt.timezone.utc).isoformat()}),overwrite=False)
    except ResourceExistsError:
        pass
    return json.loads(blob.download_blob().readall())['observed_at']


@contextmanager
def checkpoint(name):
    """Exclusive lease; advance cursor only after all events are acknowledged."""
    blob = blob_service().get_blob_client('relay-state', name + '.json')
    try:
        blob.upload_blob(b'{}', overwrite=False)
    except ResourceExistsError:
        pass
    lease = blob.acquire_lease(lease_duration=60)
    try:
        state = json.loads(blob.download_blob(lease=lease).readall())
        def commit(value):
            lease.renew()
            blob.upload_blob(json.dumps(value), overwrite=True, lease=lease)
        yield state, commit, lease.renew
    finally:
        lease.release()


def safe_json(url, bearer, expected_origin, params=None, method='GET', body=None):
    """Reject cross-origin pagination and redirects before sending credentials."""
    parsed = urlsplit(url)
    if parsed.scheme != 'https' or parsed.netloc != urlsplit(expected_origin).netloc or parsed.username or parsed.password:
        raise ValueError('Source URL is outside its approved HTTPS origin')
    response = requests.request(method, url, params=params, json=body,
        headers={'Authorization': 'Bearer ' + bearer, 'Accept': 'application/json'},
        timeout=(10, 30), allow_redirects=False)
    if response.status_code != 200:
        # Source errors can reflect credentials or source content. Never include their body.
        raise RuntimeError(f'Source request returned HTTP {response.status_code}')
    return response.json()


def era_token():
    """Prefer a renewable OAuth service credential; no interactive token cache."""
    if os.environ.get('ERA_CLIENT_ID') and os.environ.get('ERA_CLIENT_SECRET_NAME'):
        issuer = os.environ.get('ERA_ISSUER', 'https://issuer.era.eon.io')
        if issuer != 'https://issuer.era.eon.io':
            raise ValueError('Unexpected Era issuer')
        response = requests.post(issuer + '/token', data={
            'grant_type': 'client_credentials', 'client_id': os.environ['ERA_CLIENT_ID'],
            'client_secret': secret(os.environ['ERA_CLIENT_SECRET_NAME'])},
            timeout=(10, 30), allow_redirects=False)
        if response.status_code != 200:
            raise RuntimeError(f'Era service authentication returned HTTP {response.status_code}')
        return response.json()['access_token']
    if os.environ.get('ERA_BEARER_SECRET_NAME'):
        return secret(os.environ['ERA_BEARER_SECRET_NAME'])
    raise RuntimeError('An authorized Era service credential in Key Vault is required')


def graph_token():
    return credential().get_token('https://graph.microsoft.com/.default').token
