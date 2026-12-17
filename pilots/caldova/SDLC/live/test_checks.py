"""Offline tests for the narrow, user-specific read approval policy."""

import unittest
from .smoke import validate
from .model import pr_version


class ReviewPolicy(unittest.TestCase):
    def check_tool(self, user="KimR", name="wit_work_item", **params):
        params.setdefault("project", "Checkout-Release")
        validate(user, dict(server_label="managed_tools", name="ado___" + name), params)

    def test_authorized_batch(self):
        self.check_tool(action="get_batch", ids=[1, 3], expand="Fields")

    def test_authorized_bug_and_pr(self):
        self.check_tool("AishaW", action="get", id=2)
        self.check_tool(
            "AishaW",
            "repo_pull_request",
            action="get",
            pullRequestId=1,
            repositoryId="refunds-api",
        )

    def test_no_implicit_expansion_or_writes(self):
        for extra in [
            dict(action="update", id=1),
            dict(action="get", id=1, ids=[2]),
            dict(action="get", id=1, expand="All"),
            dict(action="get", id=1, project="other"),
            dict(action="get", id=1, includeDeveloperCard=True),
            dict(action="get_batch", ids=[1, 2, 3]),
            dict(action="get", id=2),
        ]:
            with self.subTest(extra=extra), self.assertRaises(ValueError):
                self.check_tool(**extra)

    def test_private_pr_route(self):
        for alias, repo, number in [
            ("KimR", "refunds-api", 1),
            ("AishaW", "checkout-web", 1),
            ("AishaW", "refunds-api", 2),
        ]:
            with self.subTest(alias=alias, repo=repo), self.assertRaises(ValueError):
                self.check_tool(
                    alias,
                    "repo_pull_request",
                    action="get",
                    repositoryId=repo,
                    pullRequestId=number,
                )

    def test_changed_pr_state_invalidates_fingerprint(self):
        before = dict(
            pullRequestId=1,
            isDraft=True,
            status="active",
            lastMergeSourceCommit=dict(commitId="a"),
            lastMergeTargetCommit=dict(commitId="b"),
        )
        for delta in [
            dict(isDraft=False),
            dict(status="completed"),
            dict(lastMergeSourceCommit=dict(commitId="c")),
        ]:
            self.assertNotEqual(pr_version(before), pr_version(dict(before, **delta)))
