"""Shorten the existing dedicated capacity guard to 25 minutes and verify it before a resume."""

from caldova.capacity import *


requested = False


def resume():
    global requested
    check(state(read()) == "Paused", "Caldova F2 is not paused")
    if STAMP.exists():
        check(
            (LOCAL / ("caldova-pause-verified-" + STAMP.read_text())).read_text()
            == CAP,
            "Prior guard incomplete",
        )
    config = guard_spec()
    check(
        config["Label"] == LABEL
        and config["WorkingDirectory"] == str(HERE.parent)
        and config["ProgramArguments"]
        == [sys.executable, "-u", "-m", "caldova.capacity", "guard"]
        and config["StartInterval"] == 60,
        "Unexpected guard",
    )
    check(
        subprocess.run(
            ["launchctl", "print", DOMAIN_ID + "/" + LABEL], capture_output=True
        ).returncode
        != 0,
        "Existing guard",
    )
    deadline = int(time.time()) + 1500
    PLIST.write_bytes(plistlib.dumps(config))
    STAMP.write_text(str(deadline))
    subprocess.run(["launchctl", "bootstrap", DOMAIN_ID, str(PLIST)], check=True)
    for i in range(40):
        if HEART.exists() and HEART.read_text() == str(deadline) + " Paused":
            break
        time.sleep(1)
    else:
        raise RuntimeError("Missing independent heartbeat")
    subprocess.run(
        ["launchctl", "print", DOMAIN_ID + "/" + LABEL],
        stdout=subprocess.DEVNULL,
        check=True,
    )
    check(
        state(read()) == "Paused" and deadline - time.time() > 1400, "Unexpected state"
    )
    print(
        "Verified pause guard",
        datetime.datetime.fromtimestamp(deadline, datetime.timezone.utc),
        flush=True,
    )
    requested = True
    call(ARM, CAP + "/resume" + VERSION, method="POST")
    for i in range(65):
        if state(read()) == "Active":
            print("Verified active", CAPNAME)
            return
        time.sleep(4)
    raise RuntimeError("Check state")


if __name__ == "__main__":
    resume()
