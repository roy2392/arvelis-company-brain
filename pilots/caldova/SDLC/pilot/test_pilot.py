from datetime import datetime, timezone
import unittest, tempfile, shutil, asyncio, json, sys
from pathlib import Path
from review import ask, ClientSession, StdioServerParameters, stdio_client


class Isolation(unittest.IsolatedAsyncioTestCase):
    async def test_boundary(self):
        for user, expected, restricted in [
            ("KimR", {"1", "3", "uat"}, "pr"),
            ("AishaW", {"2", "pr", "eng"}, "uat"),
        ]:
            with tempfile.TemporaryDirectory() as dir:
                path = Path(dir)
                root = Path(__file__).resolve().parent
                for f in [root / "server.py", *root.glob("*.json")]:
                    shutil.copy(f, path)

                def change(name, edit):
                    p = path / name
                    data = json.loads(p.read_text())
                    edit(data)
                    p.write_text(json.dumps(data))

                args = StdioServerParameters(
                    command=sys.executable, args=[str(path / "server.py"), user]
                )
                change(
                    "metadata.json",
                    lambda d: d.update(captured="2000-01-01T00:00:00+00:00"),
                )
                async with stdio_client(args) as (r, w), ClientSession(r, w) as s:
                    await s.initialize()
                    self.assertEqual(
                        (await ask(s, "resolve", release="Checkout 4.2"))["records"], []
                    )
                change(
                    "metadata.json",
                    lambda d: d.update(captured=datetime.now(timezone.utc).isoformat()),
                )
                async with stdio_client(args) as (r, w), ClientSession(r, w) as s:
                    await s.initialize()
                    tools = (await s.list_tools()).tools
                    self.assertEqual(
                        {t.name for t in tools}, {"resolve", "read_evidence"}
                    )
                    for t in tools:
                        self.assertTrue(t.annotations.readOnlyHint)
                        self.assertNotIn("user", t.inputSchema["properties"])
                    rows = (await ask(s, "resolve", release="Checkout 4.2"))["records"]
                    self.assertEqual({r["id"] for r in rows}, expected)
                    self.assertEqual(
                        (await ask(s, "resolve", release="Checkout 4.3"))["records"], []
                    )
                    for row in rows:
                        self.assertFalse(set(row) & {"title", "state", "body", "code"})
                        self.assertEqual(
                            (await ask(s, "read_evidence", record_id=row["id"]))[
                                "status"
                            ],
                            "ok",
                        )

                    async def deny(key):
                        self.assertEqual(
                            await ask(s, "read_evidence", record_id=key),
                            {"status": "withheld"},
                        )

                    for k in [restricted, "unknown", "../other"]:
                        await deny(k)
                    page = "eng" if user == "AishaW" else "uat"
                    change("confluence.json", lambda d: d[page].update(version=123))
                    await deny(page)
                    key = "2" if user == "AishaW" else "1"
                    change("azure-readback.json", lambda d: d[key].pop("url"))
                    await deny(key)
                    change("permissions.json", lambda d: d.update({user: []}))
                    for k in expected:
                        await deny(k)
                    self.assertEqual(
                        (await ask(s, "resolve", release="Checkout 4.2"))["records"], []
                    )


if __name__ == "__main__":
    unittest.main()
