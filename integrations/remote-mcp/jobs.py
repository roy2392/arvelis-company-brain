"""Owner-bound result storage. Credentials and input questions remain in memory.

Blob leases prove whether a worker is alive across replicas. A crashed worker
leaves an explicit interrupted result after its lease expires. We never replay
a user's token or silently retry a query after a process restart. Only
idempotent storage calls (lease renewal and final result writes) are retried,
on transient failures, within deadlines that end before the lease can expire.
"""
from __future__ import annotations

import asyncio
import json
import logging
import os
import time
import uuid

from azure.core.exceptions import (HttpResponseError, ResourceNotFoundError,
                                   ServiceRequestError, ServiceResponseError)
from azure.identity.aio import ManagedIdentityCredential
from azure.storage.blob.aio import BlobServiceClient
from azure.storage.blob import ContentSettings
from mcp import types
from auth import DelegationError

LOG = logging.getLogger("company_brain.jobs")
TRANSIENT_STATUS = frozenset({408, 429, 500, 502, 503, 504})


def result(payload, error=False):
    return types.CallToolResult(isError=error, content=[types.TextContent(type="text", text=json.dumps(payload))])


def transient_storage_error(exc):
    # Lease conflicts (409/412), auth failures and invalid input are permanent.
    # CancelledError is a BaseException and never reaches this check.
    if isinstance(exc, (TimeoutError, ServiceRequestError, ServiceResponseError)):
        return True
    return isinstance(exc, HttpResponseError) and exc.status_code in TRANSIENT_STATUS


class BlobJobs:
    LEASE_SECONDS = 60
    LEASE_RENEW_SECONDS = 15
    LEASE_MARGIN_SECONDS = 15
    PERSIST_SECONDS = 20  # Fits inside the query_timeout + 30 shutdown drain with release.
    RETRY_DELAYS = (0.5, 2.0)

    def __init__(self, settings, service=None, credential=None):
        self.settings = settings
        self.credential = credential
        if service is None:
            self.credential = credential or ManagedIdentityCredential(client_id=os.environ["AZURE_CLIENT_ID"])
            service = BlobServiceClient(settings.storage_account_url, credential=self.credential,
                                        connection_timeout=5, read_timeout=10, retry_total=0)
        self.service = service
        self.container = service.get_container_client(settings.storage_container)
        self.tasks = set()
        self.running = {}
        self.active = 0
        self.admission = asyncio.Lock()
        self.readiness_lock = asyncio.Lock()
        self.readiness_checked = 0.0
        self.storage_ready = False
        self.ready = False

    async def open(self):
        props = await asyncio.wait_for(self.container.get_container_properties(), 15)
        if props.get("public_access"):
            raise ValueError("The query-result container must be private")
        self.ready = True
        self.storage_ready = True
        self.readiness_checked = time.monotonic()

    async def check_ready(self):
        if not self.ready:
            return False
        async with self.readiness_lock:
            # Public health probes must not fan out unlimited storage requests.
            if time.monotonic() - self.readiness_checked >= 10:
                try:
                    props = await asyncio.wait_for(self.container.get_container_properties(), 4)
                    self.storage_ready = not props.get("public_access")
                except Exception:
                    self.storage_ready = False
                self.readiness_checked = time.monotonic()
            return self.storage_ready

    async def close(self, grace_seconds=0):
        self.ready = False
        tasks = list(self.tasks)
        if tasks and grace_seconds:
            # Planned scale-in/deployment drains work without persisting user tokens.
            # A crash or exceeded deadline remains an explicit interrupted query.
            _, pending = await asyncio.wait(tasks, timeout=grace_seconds)
            tasks = list(pending)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        await self.service.close()
        if self.credential is not None:
            await self.credential.close()

    def blob(self, owner, query_id):
        # Both components are checked even though owner is server-derived.
        if len(owner) != 64 or any(c not in "0123456789abcdef" for c in owner):
            raise ValueError("Invalid owner")
        if uuid.UUID(query_id).hex != query_id:
            raise ValueError("Invalid query ID")
        return self.container.get_blob_client(f"{owner}/{query_id}.json")

    async def write(self, blob, document, lease=None, overwrite=True, timeout=12):
        body = json.dumps(document, separators=(",", ":"))
        if len(body.encode()) > 4 * 1024 * 1024:
            raise ValueError("Query result exceeds storage limit")
        await asyncio.wait_for(blob.upload_blob(body, overwrite=overwrite, lease=lease,
                               content_settings=ContentSettings(content_type="application/json")), timeout)

    async def _retry(self, operation, deadline, attempt_timeout, retry=True):
        # Callers pass only idempotent operations; a failure is re-raised, never hidden.
        delays = iter(self.RETRY_DELAYS if retry else ())
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                raise TimeoutError("Storage retry deadline exceeded")
            try:
                return await operation(min(attempt_timeout, remaining))
            except Exception as exc:
                delay = next(delays, None)
                if (delay is None or not transient_storage_error(exc)
                        or time.monotonic() + delay >= deadline):
                    raise
                LOG.warning("storage_retry error=%s status=%s", type(exc).__name__,
                            getattr(exc, "status_code", None))
            await asyncio.sleep(delay)

    async def _persist(self, blob, document, lease, deadline, retry=True):
        # Overwriting the same leased document is idempotent; creation is not retried.
        await self._retry(lambda timeout: self.write(blob, document, lease, timeout=timeout),
                          deadline, 12, retry)

    async def _release_slot(self, owner):
        async with self.admission:
            remaining = self.running[owner] - 1
            if remaining:
                self.running[owner] = remaining
            else:
                del self.running[owner]
            self.active -= 1

    async def start(self, owner, execute):
        async with self.admission:
            if not self.ready or self.running.get(owner, 0) >= 4 or self.active >= 32:
                return result({"error": "Query capacity reached or service not ready. Retrieve current queries before starting more."}, True)
            self.running[owner] = self.running.get(owner, 0) + 1
            self.active += 1
        # This per-process limit is additionally bounded by the configured replica maximum.
        query_id = uuid.uuid4().hex
        now = time.time()
        document = {"status": "running", "queryId": query_id, "createdAt": now,
                    "expiresAt": now + self.settings.ttl_seconds}
        try:
            blob = self.blob(owner, query_id)
            await self.write(blob, document, overwrite=False)
            lease = await asyncio.wait_for(blob.acquire_lease(lease_duration=self.LEASE_SECONDS), 10)
        except BaseException:
            await self._release_slot(owner)
            raise
        task = asyncio.create_task(self._execute(owner, blob, lease, document, execute))
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        return self.pending(query_id)

    @staticmethod
    def pending(query_id):
        return result({"status": "running", "queryId": query_id,
                       "nextAction": "Call get_query_result with this queryId until complete. Do not resubmit the question."})

    async def _execute(self, owner, blob, lease, document, execute):
        async def renew():
            renewed = time.monotonic()
            while True:
                await asyncio.sleep(self.LEASE_RENEW_SECONDS)
                # Retries stop well before the last successful renewal can expire.
                await self._retry(lambda timeout: asyncio.wait_for(lease.renew(), timeout),
                                  renewed + self.LEASE_SECONDS - self.LEASE_MARGIN_SECONDS, 10)
                renewed = time.monotonic()
        heartbeat = asyncio.create_task(renew())
        operation = asyncio.create_task(execute())
        started = time.monotonic()
        persist_by = None
        try:
            done, _ = await asyncio.wait(
                {heartbeat, operation}, timeout=self.settings.query_timeout,
                return_when=asyncio.FIRST_COMPLETED,
            )
            # One shared budget covers the completed write and any failure write.
            persist_by = time.monotonic() + self.PERSIST_SECONDS
            if heartbeat in done:
                raise RuntimeError("Worker lease was lost")
            if operation not in done:
                raise TimeoutError("Fabric query deadline exceeded")
            answer = operation.result()
            document.update(status="completed", result=answer.model_dump(mode="json", by_alias=True))
            await self._persist(blob, document, lease, persist_by)
        except (Exception, asyncio.CancelledError) as exc:
            document.update(status="failed", error={
                "code": "query_interrupted" if isinstance(exc, asyncio.CancelledError) else
                        "query_timeout" if isinstance(exc, TimeoutError) else
                        "delegation_required" if isinstance(exc, DelegationError) else "upstream_failed",
                "message": ("Fabric sign-in or delegated consent is required. Reconnect this connector."
                            if isinstance(exc, DelegationError) else
                            "The query did not complete. No successful result is available. You may submit it again."),
            })
            document.pop("result", None)
            try:
                # A cancelled worker records the interruption once and does not retry.
                await self._persist(blob, document, lease,
                                    persist_by or time.monotonic() + self.PERSIST_SECONDS,
                                    retry=not isinstance(exc, asyncio.CancelledError))
            except Exception:
                pass  # An expired lease becomes an explicit interrupted result on retrieval.
        finally:
            for task in (heartbeat, operation):
                if not task.done():
                    task.cancel()
            await asyncio.gather(heartbeat, operation, return_exceptions=True)
            try:
                await asyncio.wait_for(lease.release(), 5)
            except Exception:
                pass
            await self._release_slot(owner)
            LOG.info("query_finished status=%s duration_ms=%d", document["status"],
                     (time.monotonic() - started) * 1000)

    async def poll(self, owner, query_id, wait_seconds=15):
        deadline = time.monotonic() + wait_seconds
        while True:
            try:
                answer = await asyncio.wait_for(self._poll_once(owner, query_id), 12)
            except TimeoutError:
                return result({"error": "Query storage is temporarily unavailable. Retry this query ID later."}, True)
            if answer.isError or not self._is_pending(answer) or time.monotonic() >= deadline:
                return answer
            await asyncio.sleep(min(2, max(0, deadline - time.monotonic())))

    @staticmethod
    def _is_pending(answer):
        if not answer.content or answer.content[0].type != "text":
            return False
        try:
            data = json.loads(answer.content[0].text)
            return data.get("status") == "running" and "nextAction" in data and "queryId" in data
        except (ValueError, AttributeError):
            return False

    async def _poll_once(self, owner, query_id):
        try:
            blob = self.blob(owner, query_id)
            document = json.loads(await (await blob.download_blob()).readall())
        except (ValueError, ResourceNotFoundError):
            return result({"error": "Query not found or not available to this user."}, True)
        if document["expiresAt"] <= time.time():
            return result({"error": "Query result expired. Submit a new query."}, True)
        if document["status"] == "completed":
            return types.CallToolResult.model_validate(document["result"])
        if document["status"] == "failed":
            return result({"error": document["error"]}, True)
        props = await blob.get_blob_properties()
        if props.lease.state not in ("leased", "breaking") and time.time() - document["createdAt"] > 60:
            # Completion may have raced the earlier read and released the lease.
            latest = json.loads(await (await blob.download_blob()).readall())
            if latest["expiresAt"] <= time.time():
                return result({"error": "Query result expired. Submit a new query."}, True)
            if latest["status"] == "completed":
                return types.CallToolResult.model_validate(latest["result"])
            if latest["status"] == "failed":
                return result({"error": latest["error"]}, True)
            return result({"error": {"code": "query_interrupted",
                          "message": "The worker stopped before completing this query. Submit a new query."}}, True)
        return self.pending(query_id)
