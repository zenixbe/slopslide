"""Run SlopSlide in the lab in the "at rest" scenario of issue #2: a Toggl timer runs (stand-in API, tests/fake_toggl.py)
and one thread of T3 Code works, so one blue badge spins. Nothing real is read: no Second Brain, no thread states.

    lab/start_lab.sh && . /tmp/sdesk-lab/env
    .venv/bin/python lab/demo_window.py "T3 Code" com.t3tools.t3code 3b6ea5 &      # the box that carries the badge
    .venv/bin/python lab/demo_cpu.py --sound off --battery off &
    top -b -d 10 -n 2 -p <pid of demo_cpu.py>

Extra arguments go to sdesk.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from sdesk import app, threads  # noqa: E402
from tests.fake_toggl import FakeToggl  # noqa: E402

fake = FakeToggl()
fake.set_running(fake.projects[0]["id"], "CPU-meting", hours=1.5)
threads.poll = lambda tracker: {"claude": {}, "t3": {"busy": ["a working thread"]}}     # one blue badge, always
sys.exit(app.main([*sys.argv[1:], "--toggl-url", fake.serve()]))
