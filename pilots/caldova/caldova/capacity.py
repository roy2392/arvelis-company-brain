"""Dedicated F2 only. No shared capacity resume. Independent macOS guard."""

from .cloud import *
import os, plistlib, datetime

RG = ROOT + "/resourceGroups/rg-nuvei-caldova-pilot"
CAPNAME = "nuveicaldova42017720"
CAP = RG + "/providers/Microsoft.Fabric/capacities/" + CAPNAME
VERSION = "?api-version=2023-11-01"
LOCAL = HERE.parent / ".venv"
LABEL = "com.nuvei.caldova.pause42017720"
DOMAIN_ID = "gui/" + str(os.getuid())
PLIST = LOCAL / (LABEL + ".plist")
STAMP = LOCAL / "caldova-pause-deadline"
HEART = LOCAL / "caldova-pause-heartbeat"


def read():
    r = call(ARM, CAP + VERSION, optional=True)
    if r:
        check(
            r["id"].lower() == CAP.lower()
            and r["sku"]["name"] == "F2"
            and r.get("tags", {}).get("workload") == TAG["workload"],
            "Not pilot F2",
        )
    return r


def state(r):
    return (
        r["properties"].get("state", r["properties"].get("provisioningState"))
        if r
        else "Missing"
    )


def pause():
    s = state(read())
    if s in ("Active", "Succeeded"):
        call(ARM, CAP + "/suspend" + VERSION, method="POST")
    for _ in range(90):
        s = state(read())
        if s in ("Paused", "Suspended", "Missing"):
            print("Verified capacity state", s)
            return
        time.sleep(10)
    raise ValueError("Pause unconfirmed")


def guard():
    deadline = int(STAMP.read_text())
    done = LOCAL / ("caldova-pause-verified-" + str(deadline))
    if done.exists() and done.read_text() == CAP:
        return
    current = state(read())
    HEART.write_text(str(deadline) + " " + current)
    print(datetime.datetime.now(datetime.timezone.utc).isoformat(), current, flush=True)
    if time.time() < deadline:
        return
    if current not in ("Paused", "Suspended", "Missing"):
        pause()
        current = state(read())
    if current in ("Paused", "Suspended"):
        HEART.write_text(str(deadline) + " " + current)
        done.write_text(CAP)
        print("One-time guard complete", current, flush=True)
        subprocess.run(["launchctl", "bootout", DOMAIN_ID + "/" + LABEL], check=True)


def guard_spec():
    return dict(
        Label=LABEL,
        RunAtLoad=True,
        StartInterval=60,
        WorkingDirectory=str(HERE.parent),
        ProgramArguments=[sys.executable, "-u", "-m", "caldova.capacity", "guard"],
        EnvironmentVariables={
            "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin",
            "HOME": str(Path.home()),
        },
        StandardOutPath=str(LOCAL / "caldova-guard.log"),
        StandardErrorPath=str(LOCAL / "caldova-guard.err"),
    )


def arm():
    check(not STAMP.exists() and read() is None, "Existing capacity or prior guard")
    check(
        call(ARM, RG + "?api-version=2022-09-01")["tags"] == TAG, "Wrong resource group"
    )
    # Five minutes of headroom for the scheduler and the Azure suspend operation.
    deadline = int(time.time()) + 6900
    STAMP.write_text(str(deadline))
    spec = guard_spec()
    PLIST.write_bytes(plistlib.dumps(spec))
    subprocess.run(["launchctl", "bootstrap", DOMAIN_ID, str(PLIST)], check=True)
    for _ in range(40):
        if HEART.exists() and HEART.read_text() == str(deadline) + " Missing":
            break
        time.sleep(1)
    else:
        raise ValueError("Independent pause guard did not authenticate")
    subprocess.run(
        ["launchctl", "print", DOMAIN_ID + "/" + LABEL],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    print(
        "Guard verified, pause trigger UTC",
        datetime.datetime.fromtimestamp(deadline, datetime.timezone.utc).isoformat(),
    )
    check(
        read() is None and time.time() < deadline - 6600,
        "Capacity exists or delayed start",
    )
    provision()


def provision():
    deadline = int(STAMP.read_text())
    subprocess.run(
        ["launchctl", "print", DOMAIN_ID + "/" + LABEL],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    check(
        HEART.read_text() == str(deadline) + " Missing"
        and time.time() - HEART.stat().st_mtime < 110
        and 1200 < deadline - time.time() <= 6900
        and read() is None,
        "Guard, deadline or capacity changed",
    )
    item = {
        "location": "centralus",
        "sku": {"name": "F2", "tier": "Fabric"},
        "tags": dict(TAG, pauseAtUnix=str(deadline)),
        "properties": {"administration": {"members": ["CharlotteW@" + DOMAIN]}},
    }
    call(ARM, CAP + VERSION, item, "PUT")
    for _ in range(48):
        s = state(read())
        if s in ("Active", "Failed"):
            print("Capacity", s)
            check(s == "Active", "F2 creation failed")
            return
        time.sleep(5)
    raise ValueError("Creation not confirmed")


if __name__ == "__main__":
    try:
        {
            "arm": arm,
            "guard": guard,
            "pause": pause,
            "status": lambda: print(CAPNAME, state(read())),
        }[sys.argv[1]]()
    except Failure as e:
        print(e, e.message[:200])
        sys.exit(1)
