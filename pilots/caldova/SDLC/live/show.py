"""Read back the two private conversations and check Azure DevOps directly. No inference."""

from .audit import read, ALIASES, Q, NAME
from .access import verify
import sys, time


def line(s="", colour=0, delay=0.24):
    print(f"\033[{colour}m  {s}\033[0m", flush=True)
    time.sleep(delay)


def display(user):
    if user == "access":
        import contextlib, io

        with contextlib.redirect_stdout(io.StringIO()):
            results = verify(ALIASES[1])
        print("\033[2J\033[H", end="")
        line("AZURE DEVOPS    /    Direct access check    /    KimR", "1;36")
        line()
        for label, key in [
            ("Boards items 1, 2, 3", "workItems"),
            ("checkout-web  /  main", "client"),
            ("refunds-api   /  main", "api"),
            ("refunds-api   /  PR 1", "pullRequest"),
        ]:
            status = results[key]
            line(
                f"{label:26}     HTTP {status}    "
                + ("Read" if status == 200 else "No record"),
                "1;32" if status == 200 else "1;33",
                0.48,
            )
        line()
        line("Project reader    /    Stakeholder access", "1;37")
        return
    result = read(user, True)
    print("\033[2J\033[H", end="")
    line("FOUNDRY    /    Conversation readback", "1;36")
    line(NAME + "    v1    /    " + user, "1;37")
    line()
    line(Q, "1;33")
    line()
    line("Delegated MCP    /    Azure DevOps", "1;36")
    for tool in result["tools"]:
        line("  " + tool.split("___")[1].ljust(24) + "completed", "1;37")
    line()
    line("Verified citations    /    Checkout-Release", "1;36")
    for key, rec in result["records"].items():
        label = rec["kind"] + " " + key if key != "PR1" else "Pull request 1"
        version = "rev " + str(rec["revision"]) if "revision" in rec else rec["commit"]
        line("  " + label.ljust(17) + rec["state"].ljust(10) + version, "1;37", 0.34)
    line()
    line(result["fixture"], 0)
    line()
    line("Foundry decision    /    " + result["decision"], "1;33")


if __name__ == "__main__":
    display(sys.argv[1])
