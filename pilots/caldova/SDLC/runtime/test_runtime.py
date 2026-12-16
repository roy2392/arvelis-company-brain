import unittest
from unittest.mock import patch
from xml.etree import ElementTree
from . import agents, gateway, oauth


def expanded_policy():
    from .index import parts, fragments

    xml = gateway.policy()
    for part, body in parts().items():
        xml = xml.replace(fragments.include(part, body), body)
    return ElementTree.fromstring(xml)


class Runtime(unittest.TestCase):
    def test_no_exported_record_ids_in_instructions(self):
        for alias in agents.ALIASES:
            d = agents.config(alias)
            self.assertEqual(
                d["skills"],
                [dict(type="skill_reference", name=agents.SKILL, version="1")],
            )
            self.assertIn("ask_ontology", d["instructions"])
            for literal in (
                "/edit/1",
                "/edit/2",
                "/edit/3",
                "refunds-api",
                "PR1",
                "routes.json",
                "9a30ef9d",
                "checklist v7",
            ):
                self.assertNotIn(literal, d["instructions"])
            self.assertTrue(
                all(t["require_approval"] == "always" for t in d["tools"][1:])
            )
            self.assertEqual(
                [t["server_url"] for t in d["tools"][1:]], [agents.URL, agents.GATEWAY]
            )
            self.assertFalse(d["tools"][0]["default_config"]["enabled"])

    def test_private_connections(self):
        a, b = map(agents.config, agents.ALIASES)
        self.assertNotEqual(
            a["tools"][1]["project_connection_id"],
            b["tools"][1]["project_connection_id"],
        )
        self.assertNotEqual(
            a["tools"][2]["project_connection_id"],
            b["tools"][2]["project_connection_id"],
        )
        self.assertEqual(a["tools"][1]["allowed_tools"], ["ask_ontology"])
        self.assertEqual(b["tools"][2]["allowed_tools"], ["wit_work_item"])
        self.assertEqual(
            a["tools"][2]["allowed_tools"], ["wit_work_item", "repo_pull_request"]
        )

    def test_read_scopes(self):
        self.assertEqual(oauth.scopes("AishaW"), ["wit.read", "repos.read"])
        self.assertEqual(oauth.scopes("KimR"), ["wit.read"])
        with self.assertRaises(ValueError):
            oauth.scopes("CharlotteW")

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_gateway_stays_closed_before_consent(self, _):
        policy = ElementTree.fromstring(gateway.policy())
        self.assertIsNotNone(policy.find(".//validate-azure-ad-token"))
        expression = policy.find(".//set-variable").get("value")
        self.assertEqual(expression.count(gateway.DENY), 3)
        self.assertEqual(
            policy.find(".//rewrite-uri").get("template"), "/caldova-sdlc-42017720"
        )
        self.assertEqual(
            policy.find(".//forward-request").get("follow-redirects"), "false"
        )
        self.assertIn("Checkout-Release", expression)
        self.assertIn("DateTime.UtcNow", expression)

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_clients_are_paired(self, _):
        clients = {
            "AishaW": "00000000-0000-0000-0000-000000000001",
            "KimR": "00000000-0000-0000-0000-000000000002",
        }
        expression = (
            ElementTree.fromstring(gateway.policy(clients))
            .find(".//set-variable")
            .get("value")
        )
        for letter, client in zip("AB", clients.values()):
            self.assertIn(f'who=="user{letter}" && client=="{client}"', expression)


class EventhouseRoute(unittest.TestCase):
    def test_indexed_agent_has_only_approved_gateway(self):
        from .index import catalog

        for alias in agents.ALIASES:
            agent = agents.indexed_config(alias)
            self.assertEqual(len(agent["tools"]), 2)
            remote = agent["tools"][1]
            self.assertEqual(remote["server_url"], agents.GATEWAY)
            self.assertEqual(remote["require_approval"], "always")
            self.assertEqual(
                remote["allowed_tools"],
                [t["name"] for t in catalog(alias == "AishaW")["tools"]],
            )
            self.assertNotIn("ask_ontology", agent["instructions"])
            for literal in (
                "PR1",
                "refunds-api",
                "routes.json",
                "/edit/1",
                "/edit/2",
                "/edit/3",
            ):
                self.assertNotIn(literal, agent["instructions"])
            self.assertEqual(agent["skills"][0]["version"], "1")

    def test_fixed_read_catalog(self):
        from .index import catalog, query

        dev, owner = (catalog(k)["tools"] for k in (True, False))
        self.assertEqual(
            [x["name"] for x in owner], ["resolve_checkout", "wit_work_item"]
        )
        self.assertEqual(dev[:2], owner)
        self.assertEqual(dev[0]["inputSchema"]["properties"], {})
        for tool in dev[1:]:
            schema = tool["inputSchema"]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(schema["properties"]["action"]["enum"], ["get"])
            self.assertEqual(
                schema["properties"]["project"]["enum"], ["Checkout-Release"]
            )
        for engineering in (True, False):
            kql = query(engineering)
            self.assertIn("todatetime(ExpiresUtc) > now()", kql)
            self.assertIn("todatetime(CapturedUtc) <= now()", kql)
            self.assertIn("Developer" if engineering else "ProductOwner", kql)
            self.assertNotIn("ProductOwner" if engineering else "Developer", kql)
            self.assertNotIn("context.", kql)

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_identity_is_only_used_for_new_metadata_request(self, _):
        from .index import HOST

        root = expanded_policy()
        requests = root.findall(".//send-request")
        self.assertEqual(len(requests), 3)
        for downstream in requests[1:]:
            self.assertEqual(downstream.get("mode"), "new")
            self.assertEqual(
                downstream.findtext("set-url"),
                "https://mcp.dev.azure.com/caldova-sdlc-42017720",
            )
            self.assertIn(
                'GetValueOrDefault("Authorization"',
                downstream.findtext("set-header[@name='Authorization']/value"),
            )
            self.assertIn('args["action"]="get"', downstream.findtext("set-body"))
            self.assertNotIn("context.Request.Body", downstream.findtext("set-body"))
        req = requests[0]
        self.assertEqual(req.get("mode"), "new")
        self.assertEqual(req.findtext("set-url"), HOST + "/v1/rest/query")
        self.assertEqual(
            root.findall(".//authentication-managed-identity"),
            req.findall("authentication-managed-identity"),
        )
        self.assertNotIn("Authorization", ElementTree.tostring(req, encoding="unicode"))
        expr = root.find(".//set-variable").get("value")
        self.assertIn("return dev ? id==2 : id==1 || id==3", expr)
        self.assertIn('!dev || !scopes.Contains("repos.read")', expr)
        self.assertIn('action!="get"', expr)
        self.assertIn("!args.Properties().Any()", expr)

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_gateway_error_handling_cannot_forward_denied_requests(self, _):
        root = expanded_policy()
        blocked = root.find("./inbound/choose/when")
        self.assertIn('!(bool)context.Variables["permitted"]', blocked.get("condition"))
        self.assertEqual(blocked.find("return-response/set-status").get("code"), "403")
        invalid = blocked.find("choose/when")
        self.assertEqual(invalid.find("return-response/set-status").get("code"), "422")
        for required in ("userA", "userB", "wit.read", 'return method!="tools/call"'):
            self.assertIn(required, invalid.get("condition"))
        self.assertIsNone(blocked.find(".//send-request"))
        self.assertIsNone(blocked.find(".//forward-request"))
        self.assertEqual(
            root.find("./on-error/choose/when/return-response/set-status").get("code"),
            "401",
        )
        self.assertEqual(
            root.find("./on-error/return-response/set-status").get("code"), "403"
        )


class Approval(unittest.TestCase):
    def test_one_required_approval_per_project(self):
        from . import demo, index, review

        for user in agents.ALIASES:
            dev = user == "AishaW"
            d = demo.config(user)
            demo.verify(d, d)
            self.assertEqual(d["tools"][1]["allowed_tools"], [review.NAME])
            self.assertEqual(d["tools"][1]["require_approval"], "always")
            self.assertEqual(
                d["tools"][1]["project_connection_id"],
                agents.link(user, agents.GATEWAY_CONN),
            )
            catalog = index.extended_catalog(dev)["tools"]
            self.assertEqual(catalog[:-1], index.catalog(dev)["tools"])
            schema = catalog[-1]["inputSchema"]
            self.assertFalse(schema["additionalProperties"])
            self.assertEqual(schema["required"], ["project", "release", "reads"])
            self.assertEqual(
                schema["properties"]["reads"]["enum"],
                [review.DEV if dev else review.OWNER],
            )
            self.assertNotIn("routes.json", d["instructions"])
        with self.assertRaises(ValueError):
            demo.config("CharlotteW")

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_pair_bound_to_role_and_validated_before_release(self, _):
        from . import review

        root = expanded_policy()
        cond = root.find(".//set-variable").get("value")
        for required in (
            review.NAME,
            review.DEV,
            review.OWNER,
            "args.Properties().Count()==3",
            '!dev || scopes.Contains("repos.read")',
        ):
            self.assertIn(required, cond)
        expr = {v.get("name"): v.get("value") for v in root.findall(".//set-variable")}
        for x in (
            '"bug" : "story"',
            '"fix" : "acceptance"',
            '"PR1" : "3"',
            '"2" : "1"',
            "FixesBug=2",
            "rows.Count!=2",
        ):
            self.assertIn(x, expr["routes"])
        for key in ("first", "second"):
            self.assertIn('record["rev"]', expr[key])
            self.assertEqual("SHA256" in expr[key], key == "second")
            self.assertIn('["isError"]', expr[key])
            self.assertIn('["id"]!=expected', expr[key])

    @patch.object(gateway, "subjects", return_value=["userA", "userB"])
    def test_fragments_within_limit_and_pinned(self, _):
        from .index import parts, fragments

        xml = gateway.policy()
        self.assertLess(len(xml.encode()), 16384)
        for name, body in parts().items():
            self.assertLess(len(("<fragment>" + body + "</fragment>").encode()), 16384)
            self.assertEqual(xml.count(fragments.include(name, body)), 1)
            self.assertNotEqual(
                fragments.name(name, body), fragments.name(name, body + " ")
            )

    def test_fragment_readback_checks_policy_and_nesting(self):
        from .fragments import normalized

        self.assertEqual(
            normalized("<fragment><value>x &amp; y</value></fragment>"),
            normalized("<fragment>\n <value>x &amp;amp; y</value>\n</fragment>"),
        )
        self.assertNotEqual(
            normalized("<fragment><choose><a/></choose></fragment>"),
            normalized("<fragment><choose/><a/></fragment>"),
        )
        self.assertNotEqual(
            normalized("<fragment><value>get</value></fragment>"),
            normalized("<fragment><value>put</value></fragment>"),
        )
