import asyncio
import base64
from contextlib import asynccontextmanager, redirect_stdout
import copy
import io
import json
import os
from pathlib import Path
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from unittest.mock import AsyncMock, Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import validate_mcp_client_policy as policy

TENANT = "00000000-0000-0000-0000-000000000001"
BACKEND = "00000000-0000-0000-0000-000000000002"
NATIVE = "00000000-0000-0000-0000-000000000003"
CLAUDE = "aaaaaaaa-0000-0000-0000-000000000004"
OTHER = "00000000-0000-0000-0000-000000000005"
SUB = "00000000-0000-0000-0000-000000000006"
URL = "https://brain.example.com/mcp"
CONFIG = policy.common.configuration(URL, TENANT, BACKEND, NATIVE)
TARGET = policy.target_config(SUB, "test-group", "test-app", CLAUDE, "test-app--baseline")


def token(expires=None, **changes):
    claims = {"iss": CONFIG["issuer"], "aud": BACKEND, "tid": TENANT, "azp": NATIVE,
              "scp": "tool.execute", "ver": "2.0", "exp": expires or time.time() + 4000}
    claims.update(changes)
    return "header." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=") + ".signature"


def state(phase="baseline", clients=None):
    name = "test-app--" + phase
    clients = clients if clients is not None else [CLAUDE, OTHER] if phase == "deny" else [NATIVE, CLAUDE, OTHER]
    template = {"revisionSuffix": phase, "containers": [{"name": "mcp",
        "image": "registry.azurecr.io/mcp@sha256:" + "a" * 64,
        "env": [{"name": key, "value": value} for key, value in {
            "MCP_ALLOWED_CLIENT_IDS": ",".join(clients), "MCP_PUBLIC_URL": URL,
            "ENTRA_CLIENT_ID": BACKEND, "FABRIC_TENANT_ID": TENANT,
            "MCP_REQUIRED_SCOPE": "tool.execute", "ARBITRARY_SETTING": "PRIVATE_VALUE"}.items()],
        "resources": {"cpu": .5}}], "scale": {"minReplicas": 1, "maxReplicas": 2, "cooldownPeriod": 600,
            "pollingInterval": 30, "rules": [{"name": "concurrent-requests", "http": {"auth": [], "metadata": {"concurrentRequests": "10"}}}]}}
    app = {"id": f"/subscriptions/{SUB}/resourceGroups/test-group/providers/Microsoft.App/containerApps/test-app",
        "identity": {"type": "UserAssigned", "userAssignedIdentities": {"PRIVATE_ID": {}}}, "location": "westus",
        "properties": {"provisioningState": "Succeeded", "latestRevisionName": name, "latestReadyRevisionName": name,
            "managedEnvironmentId": "PRIVATE_ENVIRONMENT", "template": copy.deepcopy(template),
            "configuration": {"activeRevisionsMode": "Single", "secrets": [{"name": "obo", "keyVaultUrl": "PRIVATE_REFERENCE"}],
                "ingress": {"fqdn": "brain.example.com", "traffic": [{"latestRevision": True, "weight": 100}]}}}}
    revision = {"name": name, "properties": {"active": True, "trafficWeight": 100, "replicas": 1,
        "healthState": "Healthy", "provisioningState": "Provisioned", "runningState": "Running", "template": template}}
    return {"app": app, "revisions": [revision]}


class StateTests(unittest.TestCase):
    def test_revision_projection_omissions_do_not_hide_application_drift(self):
        def projected(phase):
            value=state(phase)
            app=value["app"]["properties"]["template"]
            app["customMetricsSettings"]=None
            app["containers"][0]["imageType"]="ContainerImage"
            app["containers"][0]["resources"]["ephemeralStorage"]="2Gi"
            app["containers"][0]["probes"]=[
                {"type":kind,"initialDelaySeconds":delay,"httpGet":{"host":"","httpHeaders":[],"path":path,"port":8000}}
                for kind,delay,path in (("Liveness",10,"/healthz"),("Readiness",0,"/readyz"),("Startup",0,"/healthz"))]
            revision=copy.deepcopy(app)
            value["revisions"][0]["properties"]["template"]=revision
            del revision["customMetricsSettings"]
            del revision["containers"][0]["imageType"]
            del revision["containers"][0]["resources"]["ephemeralStorage"]
            for probe in revision["containers"][0]["probes"]:
                del probe["httpGet"]["host"]
                del probe["httpGet"]["httpHeaders"]
                if probe["initialDelaySeconds"]==0:del probe["initialDelaySeconds"]
            scale=revision["scale"]
            scale["cooldownPeriod"]=None
            scale["pollingInterval"]=None
            del scale["rules"][0]["http"]["auth"]
            return value
        original=policy.inspect_state(projected("baseline"),CONFIG,TARGET,"test-app--baseline")
        for phase in ("deny","restore"):
            result=policy.inspect_state(projected(phase),CONFIG,TARGET,"test-app--"+phase,original,phase)
            self.assertEqual(result["normalized_sha256"],original["normalized_sha256"])
        for field,value in (("cooldownPeriod",300),("pollingInterval",60),("minReplicas",2)):
            changed=projected("deny")
            changed["app"]["properties"]["template"]["scale"][field]=value
            with self.subTest(field=field),self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(changed,CONFIG,TARGET,"test-app--deny",original,"deny")
        for field,value in (("cooldownPeriod",300),("pollingInterval",60)):
            changed=projected("deny")
            changed["revisions"][0]["properties"]["template"]["scale"][field]=value
            with self.subTest(revision_field=field),self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(changed,CONFIG,TARGET,"test-app--deny",original,"deny")
            changed=projected("baseline")
            changed["app"]["properties"]["template"]["scale"][field]=value
            with self.subTest(missing_nondefault_field=field),self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(changed,CONFIG,TARGET,"test-app--baseline")
        changed=projected("deny")
        changed["revisions"][0]["properties"]["template"]["scale"]["rules"][0]["http"]["auth"]=[{"secretRef":"unreviewed"}]
        with self.assertRaises(policy.PolicyFailure):
            policy.inspect_state(changed,CONFIG,TARGET,"test-app--deny",original,"deny")
        for change in (lambda t:t.update(customMetricsSettings={"unreviewed":True}),
                       lambda t:t["containers"][0].update(imageType="OtherImageType"),
                       lambda t:t["containers"][0]["resources"].update(ephemeralStorage="4Gi"),
                       lambda t:t["containers"][0]["probes"][1].update(initialDelaySeconds=5),
                       lambda t:t["containers"][0]["probes"][1]["httpGet"].update(host="other.example"),
                       lambda t:t["containers"][0]["probes"][1]["httpGet"].update(httpHeaders=[{"name":"Other","value":"x"}])):
            changed=projected("baseline")
            change(changed["app"]["properties"]["template"])
            with self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(changed,CONFIG,TARGET,"test-app--baseline")

    def test_observed_policy_ids_must_already_be_canonical_lowercase(self):
        original=policy.inspect_state(state(),CONFIG,TARGET,"test-app--baseline")
        for phase in ("baseline","deny","restore"):
            clients=[CLAUDE.upper(),OTHER] if phase=="deny" else [NATIVE,CLAUDE.upper(),OTHER]
            with self.subTest(phase=phase),self.assertRaises(policy.PolicyFailure) as error:
                policy.inspect_state(state(phase,clients),CONFIG,TARGET,"test-app--"+phase,
                                     None if phase=="baseline" else original,phase)
            self.assertEqual(policy.error_code(error.exception),"unexpected_policy")

    def test_exact_removal_and_restoration_preserve_every_other_client_and_configuration(self):
        original = policy.inspect_state(state(), CONFIG, TARGET, "test-app--baseline")
        for phase in ("deny", "restore"):
            result = policy.inspect_state(state(phase), CONFIG, TARGET, "test-app--" + phase, original, phase)
            self.assertEqual(result["normalized_sha256"], original["normalized_sha256"])
        for phase, clients in (("deny", [CLAUDE]), ("deny", [CLAUDE, OTHER, NATIVE]),
                               ("restore", [NATIVE, CLAUDE]), ("baseline", [NATIVE, OTHER])):
            with self.subTest(phase=phase, clients=len(clients)), self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(state(phase, clients), CONFIG, TARGET, "test-app--" + phase,
                                     None if phase == "baseline" else original, phase)

    def test_unexpected_traffic_old_replicas_revision_and_config_are_rejected(self):
        original = policy.inspect_state(state(), CONFIG, TARGET, "test-app--baseline")
        variants = []
        value=state("deny"); value["app"]["properties"]["configuration"]["activeRevisionsMode"]="Multiple"; variants.append(value)
        value=state("deny"); value["app"]["properties"]["configuration"]["ingress"]["traffic"][0]["weight"]=99; variants.append(value)
        value=state("deny"); value["app"]["properties"]["latestReadyRevisionName"]="test-app--baseline"; variants.append(value)
        value=state("deny"); value["revisions"][0]["properties"]["template"]["scale"]["cooldownPeriod"]=300; variants.append(value)
        value=state("deny"); value["app"]["identity"]={"type":"SystemAssigned"}; variants.append(value)
        value=state("deny"); value["app"]["properties"]["template"]["scale"]["cooldownPeriod"]=300
        value["revisions"][0]["properties"]["template"]["scale"]["cooldownPeriod"]=300; variants.append(value)
        for active, traffic, replicas in ((True,0,0),(False,1,0),(False,0,1)):
            value=state("deny")
            value["revisions"].append({"name":"test-app--old","properties":{"active":active,"trafficWeight":traffic,"replicas":replicas}})
            variants.append(value)
        for value in variants:
            with self.subTest(case=variants.index(value)), self.assertRaises(policy.PolicyFailure):
                policy.inspect_state(value, CONFIG, TARGET, "test-app--deny", original, "deny")

    def test_cli_reads_only_show_list_are_bounded_and_detect_unstable_state(self):
        app = state()["app"]
        with patch.object(policy.subprocess, "run", side_effect=[
            subprocess.CompletedProcess([],0,json.dumps(app),""),
            subprocess.CompletedProcess([],0,json.dumps(state()["revisions"]),""),
            subprocess.CompletedProcess([],0,json.dumps(app),"")]) as run:
            policy.read_cloud_state(TARGET)
        self.assertEqual([call.args[0][1:4] for call in run.call_args_list],
                         [["containerapp","show","--subscription"],["containerapp","revision","list"],["containerapp","show","--subscription"]])
        self.assertTrue(all(call.kwargs["timeout"]==30 for call in run.call_args_list))
        with patch.object(policy, "cli_json", side_effect=[app,[],{}]), self.assertRaises(policy.PolicyFailure):
            policy.read_cloud_state(TARGET)
        with patch.object(policy.subprocess,"run",side_effect=subprocess.TimeoutExpired("PRIVATE",30)):
            with self.assertRaises(policy.PolicyFailure) as error: policy.read_cloud_state(TARGET)
        self.assertEqual(policy.error_code(error.exception),"cloud_read_failed")

    def test_token_claim_and_lifetime_preconditions(self):
        policy.token_validity(token(),CONFIG,minimum_lifetime=2700)
        for changes in ({"iss":"PRIVATE"},{"aud":OTHER},{"tid":OTHER},{"azp":CLAUDE},{"scp":"other"},
                        {"exp":time.time()-1},{"exp":True},{"exp":float("inf")}):
            with self.subTest(changes=list(changes)), self.assertRaises(Exception):
                policy.token_validity(token(**changes),CONFIG)

    def test_private_atomic_files_preserve_symlinks_and_existing_receipts(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=policy.create_phase_directory(Path(folder)/"phases")
            self.assertEqual(stat.S_IMODE(directory.stat().st_mode),0o700)
            evidence=directory/"receipt.json"
            policy.private_create(evidence,{"status":"incomplete"})
            self.assertEqual(stat.S_IMODE(evidence.stat().st_mode),0o600)
            with self.assertRaises(policy.PolicyFailure):policy.private_path(evidence)
            link=directory/"symlink.json"; link.symlink_to(directory/"absent.json")
            with self.assertRaises(policy.PolicyFailure):policy.private_path(link)
            with self.assertRaises(FileExistsError):policy.private_create(link,{})
            self.assertTrue(link.is_symlink())
            self.assertFalse((directory/"absent.json").exists())
            signal=directory/"deny-ready.json"
            policy.private_create(signal,{"phase":"deny","expected_revision":"test-app--deny"})
            self.assertEqual(policy.signal_revision(directory,"deny",TARGET),"test-app--deny")
            os.chmod(signal,0o644)
            with self.assertRaises(policy.PolicyFailure):policy.signal_revision(directory,"deny",TARGET)

    def test_default_plan_is_offline_and_creates_no_files(self):
        with tempfile.TemporaryDirectory() as folder:
            args=["--public-url",URL,"--tenant-id",TENANT,"--backend-client-id",BACKEND,
                "--validation-client-id",NATIVE,"--claude-client-id",CLAUDE,"--subscription-id",SUB,
                "--resource-group","test-group","--container-app-name","test-app","--baseline-revision","test-app--baseline",
                "--phase-dir",str(Path(folder)/"phases"),"--evidence",str(Path(folder)/"receipt.json")]
            with patch.object(policy,"run_validation",side_effect=AssertionError("live")), \
                 patch.object(policy.subprocess,"run",side_effect=AssertionError("cloud")),redirect_stdout(io.StringIO()) as output:
                self.assertEqual(policy.main(args),0)
            self.assertEqual(json.loads(output.getvalue())["network_calls"],0)
            self.assertEqual(list(Path(folder).iterdir()),[])


class FlowTests(unittest.IsolatedAsyncioTestCase):
    async def run_case(self, *, negative_status=401, bad_deny=None, bad_restore=None, expired_phase=None, signal_error=None):
        now=[time.time()]
        credential=token(expires=now[0]+4000)
        login=Mock(return_value=credential)
        states=iter([state(),bad_deny or state("deny"),bad_restore or state("restore")])
        reads=Mock(side_effect=lambda _:next(states))
        probes=[]; waits=[]
        async def positive(config,value):probes.append(("positive",value))
        async def negative(config,value):probes.append(("negative",value));return negative_status
        async def wait(directory,phase,target,timeout):
            waits.append(phase)
            if expired_phase==phase:now[0]+=5000
            if signal_error==phase:raise policy.PolicyFailure("phase_signal_timeout")
            return "test-app--"+phase
        with tempfile.TemporaryDirectory() as folder:
            directory=policy.create_phase_directory(Path(folder)/"phases")
            result=await policy.run_validation(CONFIG,TARGET,directory,login=login,state_reader=reads,
                wait_signal=wait,positive=positive,negative=negative,clock=lambda:now[0])
            markers={path.name:json.loads(path.read_text()) for path in directory.iterdir()}
        return result,probes,waits,login,credential,markers

    async def test_same_single_token_positive_negative_positive_and_private_receipt(self):
        result,probes,waits,login,credential,markers=await self.run_case()
        self.assertEqual(result["status"],"passed")
        self.assertEqual(login.call_count,1)
        self.assertEqual(probes,[("positive",credential),("negative",credential),("positive",credential)])
        self.assertEqual(waits,["deny","restore"])
        self.assertEqual(markers["deny-checked.json"],{"restore_required":True,"denial_passed":True})
        serialized=json.dumps(result)
        for forbidden in (credential,NATIVE,CLAUDE,TENANT,BACKEND,"PRIVATE",URL,"test-app--"):
            self.assertNotIn(forbidden,serialized)

    async def test_failed_negative_still_waits_for_and_checks_restore(self):
        result,probes,waits,*_=await self.run_case(negative_status=200)
        self.assertEqual(result["status"],"failed")
        self.assertEqual(waits,["deny","restore"])
        self.assertTrue(result["phases"]["restore"]["passed"])
        self.assertEqual([name for name,_ in probes],["positive","negative","positive"])

    async def test_wrong_policy_rejected_before_negative_probe_and_restore_still_runs(self):
        result,probes,waits,*_=await self.run_case(bad_deny=state("deny",[CLAUDE]))
        self.assertEqual(result["status"],"inconclusive")
        self.assertEqual([name for name,_ in probes],["positive","positive"])
        self.assertEqual(waits,["deny","restore"])

    async def test_uppercase_claude_policy_is_rejected_before_negative_probe(self):
        result,probes,waits,*_=await self.run_case(bad_deny=state("deny",[CLAUDE.upper(),OTHER]))
        self.assertEqual(result["status"],"inconclusive")
        self.assertEqual(result["phases"]["deny"]["error_code"],"unexpected_policy")
        self.assertEqual([name for name,_ in probes],["positive","positive"])
        self.assertEqual(waits,["deny","restore"])

    async def test_expired_token_is_inconclusive_but_cloud_restoration_is_observed(self):
        result,probes,waits,*_=await self.run_case(expired_phase="deny")
        self.assertEqual(result["status"],"inconclusive")
        self.assertEqual([name for name,_ in probes],["positive"])
        self.assertEqual(waits,["deny","restore"])
        self.assertTrue(result["phases"]["restore"]["policy_and_configuration_restored"])
        self.assertFalse(result["phases"]["restore"]["passed"])

    async def test_missing_restoration_is_incomplete_not_a_passed_denial_drill(self):
        result,_,waits,*_=await self.run_case(signal_error="restore")
        self.assertTrue(result["phases"]["deny"]["passed"])
        self.assertEqual(result["status"],"incomplete")
        self.assertEqual(waits,["deny","restore"])

    async def test_signal_wait_has_exact_deadline_and_rejects_symlink(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=policy.create_phase_directory(Path(folder)/"phases")
            now=[0.0]
            async def sleep(seconds):now[0]+=seconds
            with self.assertRaises(policy.PolicyFailure):
                await policy.await_signal(directory,"deny",TARGET,5,clock=lambda:now[0],sleep=sleep)
            self.assertEqual(now[0],5)
            (directory/"deny-ready.json").symlink_to(directory/"missing")
            with self.assertRaises(policy.PolicyFailure):policy.signal_revision(directory,"deny",TARGET)

    async def test_positive_probe_constructs_a_new_session_each_time(self):
        sessions=[]
        @asynccontextmanager
        async def fresh(config,credential):
            session=object();sessions.append(session);yield session
        with patch.object(policy.access,"authenticated_session",side_effect=fresh), \
             patch.object(policy.access,"discover",new=AsyncMock()) as discover:
            await policy.positive_probe(CONFIG,"same-token")
            await policy.positive_probe(CONFIG,"same-token")
        self.assertIsNot(sessions[0],sessions[1])
        self.assertEqual(discover.await_count,2)

    async def test_negative_probe_uses_fresh_http_clients_without_session_or_cookie_headers(self):
        clients=[]; requests=[]
        class Client:
            def __init__(self,**kwargs):
                self.options=kwargs;clients.append(self)
            async def __aenter__(self):return self
            async def __aexit__(self,*args):return None
            async def post(self,url,**kwargs):
                requests.append(kwargs)
                return type("Response",(),{"status_code":401})()
        with patch.object(policy.access.httpx,"AsyncClient",Client):
            self.assertEqual(await policy.access.expired_status(CONFIG,"same-token"),401)
            self.assertEqual(await policy.access.expired_status(CONFIG,"same-token"),401)
        self.assertEqual(len(clients),2)
        self.assertIsNot(clients[0],clients[1])
        self.assertTrue(all(client.options["follow_redirects"] is False for client in clients))
        for request in requests:
            self.assertEqual(request["headers"]["Authorization"],"Bearer same-token")
            self.assertFalse({"cookie","mcp-session-id"} & {key.lower() for key in request["headers"]})

    async def test_network_failure_does_not_skip_restore(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=policy.create_phase_directory(Path(folder)/"phases")
            stages=iter([state(),state("deny"),state("restore")])
            waits=[]
            async def wait(directory,phase,target,timeout):
                waits.append(phase);return "test-app--"+phase
            result=await policy.run_validation(CONFIG,TARGET,directory,login=lambda _:token(),
                state_reader=lambda _:next(stages),wait_signal=wait,positive=AsyncMock(),
                negative=AsyncMock(side_effect=TimeoutError("PRIVATE NETWORK ERROR")))
        self.assertEqual(result["status"],"inconclusive")
        self.assertEqual(waits,["deny","restore"])
        self.assertTrue(result["phases"]["restore"]["passed"])
        self.assertNotIn("PRIVATE",json.dumps(result))

    async def test_broken_progress_output_cannot_skip_restoration_or_corrupt_baseline(self):
        with tempfile.TemporaryDirectory() as folder:
            directory=policy.create_phase_directory(Path(folder)/"phases")
            stages=iter([state(),state("deny"),state("restore")])
            waits=[]
            async def wait(directory,phase,target,timeout):
                waits.append(phase);return "test-app--"+phase
            result=await policy.run_validation(CONFIG,TARGET,directory,login=lambda _:token(),
                state_reader=lambda _:next(stages),wait_signal=wait,positive=AsyncMock(),
                negative=AsyncMock(return_value=401),progress=Mock(side_effect=BrokenPipeError("PRIVATE")))
        self.assertEqual(result["status"],"passed")
        self.assertEqual(waits,["deny","restore"])
        self.assertTrue(result["phases"]["baseline"]["passed"])
        self.assertTrue(result["phases"]["restore"]["passed"])

    async def test_unknown_error_prose_never_enters_receipt(self):
        with tempfile.TemporaryDirectory() as folder:
            result=await policy.run_validation(CONFIG,TARGET,Path(folder),login=Mock(side_effect=RuntimeError("PRIVATE TOKEN RAW ERROR")))
        self.assertEqual(result["status"],"inconclusive")
        self.assertNotIn("PRIVATE",json.dumps(result))
        self.assertEqual(policy.error_code(policy.PolicyFailure(["PRIVATE"])),"validation_operation_failed")


if __name__ == "__main__":
    unittest.main()
