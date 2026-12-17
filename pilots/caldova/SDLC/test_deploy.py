"""Network-free deployment and read boundary checks."""

import json
import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from . import deploy
from .runtime import demo, checkout, review, optimizer


class Deployment(unittest.TestCase):
    def test_architecture(self):
        diagrams = ElementTree.parse(
            deploy.hosted.ROOT / "Caldova-Architecture.drawio"
        ).getroot()
        self.assertEqual(
            [d.get("name") for d in diagrams],
            [
                "HLD-MSFT · Checkout runtime",
                "HLD",
                "HLD-LEONID",
                "Overview",
                "HLD-MSFT",
                "Flow",
            ],
        )
        self.assertEqual(len(set(d.get("id") for d in diagrams)), 6)

    def test_budget(self):
        base = dict(
            asOfUtc="2026-12-16",
            postedMonthToDateUSD={"a": 6},
            estimatedModelUsageSinceDec13USD=4,
        )
        deploy.admit(base)
        for bad in [
            dict(asOfUtc="2027-01-01"),
            dict(postedMonthToDateUSD={"a": 30}),
            dict(estimatedModelUsageSinceDec13USD=float("nan")),
        ]:
            with self.assertRaises(ValueError):
                deploy.admit(base | bad)

    def test_create_missing_then_redeploy_then_drift(self):
        alias = "KimR"

        def saved(v, d):
            return {"versions": {"latest": {"version": str(v), "definition": d}}}

        old = saved(3, demo.a.indexed_config(alias))
        store = {"/agents/" + demo.a.CANDIDATE: old}
        path = "/agents/" + demo.DEMO
        writes = []

        def api(a, p, body=None, **kwargs):
            self.assertEqual(a, alias)
            if body is not None:
                self.assertEqual(p, path + "/versions")
                writes.append(p)
                store[path] = saved(1, body["definition"])
            return store.get(p)

        with (
            patch.object(demo, "client", return_value="pilot"),
            patch.object(demo.a, "api", side_effect=api),
            patch.object(
                demo,
                "call",
                return_value={
                    "properties": {
                        "value": "pilot Outside release review "
                        + review.NAME
                        + " "
                        + " ".join(
                            demo.fragments.name(k, v)
                            for k, v in demo.index.parts().items()
                        )
                    }
                },
            ),
        ):
            self.assertFalse(demo.deploy(alias, plan=True))
            self.assertEqual(writes, [])
            self.assertTrue(demo.deploy(alias, apply=True))
            self.assertTrue(demo.deploy(alias, apply=True))
            store[path]["versions"]["latest"]["definition"]["skills"][0]["version"] = (
                "2"
            )
            with self.assertRaises(ValueError):
                demo.deploy(alias, apply=True)
            self.assertEqual(writes, [path + "/versions"])

    def test_only_one_exact_approval(self):
        skill = dict(
            type="function_call",
            name="skill",
            arguments=json.dumps({"skill": demo.a.SKILL}),
        )
        req = dict(
            type="mcp_approval_request",
            server_label="managed_tools",
            name=checkout.TOOL,
            id="one",
            arguments=json.dumps(review.fields(False)),
        )
        self.assertTrue(checkout.approval([skill, req], False, True)[0]["approve"])
        for items in [
            [req],
            [skill, req, req],
            [skill, req, {"type": "mcp_call"}],
            [skill, req | dict(arguments=json.dumps(review.fields(True)))],
            [skill | dict(name="other"), req],
        ]:
            with self.assertRaises(ValueError):
                checkout.approval(items, False, True)

    def test_denied(self):
        msg = dict(
            type="message",
            content=[
                dict(text="Tool approval was denied by the user." + checkout.REFUSAL)
            ],
        )
        checkout.validate("KimR", [msg], False)
        for extra in [
            dict(type="mcp_call"),
            dict(type="message", content=[dict(text="https://example.org")]),
        ]:
            with self.assertRaises(ValueError):
                checkout.validate("KimR", [msg, extra], False)

    def test_proposal_only(self):
        ids = [f"{i:032x}" for i in range(8)]
        self.assertEqual(
            optimizer.body("KimR", ids)["target_configuration"]["version"], "1"
        )
        with self.assertRaises(ValueError):
            optimizer.body("KimR", ids[:7] + ids[:1])

    def test_pause_on_failure(self):
        from .live import guard

        with (
            patch.object(guard, "resume"),
            patch.object(guard, "requested", True),
            patch.object(checkout, "run"),
            patch.object(deploy, "fabric_readback", side_effect=ValueError("drift")),
            patch.object(deploy.capacity, "pause") as pause,
            patch.object(
                deploy.capacity,
                "read",
                return_value={"properties": {"state": "Paused"}},
            ),
        ):
            with self.assertRaisesRegex(ValueError, "drift"):
                deploy.live()
            pause.assert_called_once()
