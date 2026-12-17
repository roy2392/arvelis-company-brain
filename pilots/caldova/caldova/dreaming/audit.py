"""Read-only pilot inventory and aggregate checks on saved Foundry receipts."""
import json
from datetime import datetime, timezone

from ..check_playground import report
from ..cloud import ARM, BASE, ENDPOINT, NAME, call, check
from ..monitor import INS
from ..play_agent import SKILL


def count_receipts(results):
    rows = list(results["users"].values())
    check(len(rows) == 2, "Missing paired results")
    valid = [r["referenceMatched"] is True and bool(r["citation"])
             and r["foreignContent"] is False for r in rows]
    clean = [r["toolStatus"] == "completed" and r["workIQStatus"] == [200]
             for r in rows]
    return {
        "runs": len(rows),
        "answerAndCitationVerified": sum(valid),
        "successfulSingleRead": sum(clean),
        "answersDespiteFailedRead": sum(ok and not read for ok, read in zip(valid, clean)),
        "allChecksPassed": sum(ok and read for ok, read in zip(valid, clean)),
    }


def inventory():
    projects = {}
    for project in (NAME, "nuvei-review-a", "nuvei-review-b"):
        host = ENDPOINT.rsplit("/", 1)[0] + "/" + project
        jobs = call(host, "/agent_optimization_jobs?api-version=v1")
        links = call(ARM, BASE + "/projects/" + project +
                     "/connections?api-version=2025-04-01-preview")
        check(not links.get("nextLink"), "Incomplete project connections")
        telemetry = [c["properties"]["target"] for c in links["value"]
                     if c["properties"]["category"] == "AppInsights"]
        skill = call(host, "/skills/" + SKILL + "/versions/1?api-version=v1")
        check(skill["name"] == SKILL and str(skill["version"]) == "1", "Skill drift")
        projects[project] = {
            "visibleJobsFirstPage": len(jobs["data"]),
            "moreJobs": jobs["has_more"],
            "applicationInsightsLinks": len(telemetry),
            "pilotInsightsLinked": INS.lower() in [t.lower() for t in telemetry],
            "skill": SKILL + ":1",
        }
    return projects


if __name__ == "__main__":
    # report() checks the agent, approval, tool path, actual answer, citation and
    # cross-user markers against private evidence. Never export its raw results.
    baseline = {v: count_receipts(report(v)) for v in ("2", "4")}
    projects = inventory()
    print(json.dumps({
        "checkedUtc": datetime.now(timezone.utc).isoformat(),
        "projects": projects,
        "historicalEndpointReceiptsByAgentVersion": baseline,
        "optimizerComparison": False,
    }, indent=2))
