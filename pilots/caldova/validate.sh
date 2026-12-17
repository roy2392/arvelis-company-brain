#!/bin/sh
# No cloud identity required. Use the pilot's Python environment.
set -eu
cd "$(dirname "$0")"
python -m pip check
python -m SDLC.deploy plan
python -m unittest discover -s .
python -m unittest SDLC.test_deploy SDLC.live.test_checks SDLC.runtime.test_runtime \
  caldova.test_note_reader caldova.dreaming.test_audit caldova.dreaming.test_experiment \
  caldova.dreaming.test_nightly caldova.dreaming.test_release
python SDLC/pilot/test_pilot.py
(cd SDLC/repos/checkout-web && node --test)
(cd SDLC/repos/refunds-api && python -m unittest)
(cd SDLC/proposal && python -m unittest)
