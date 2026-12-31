"""When sdesk looks at the pointer and at its windows (issue #30). No toolkit, no X: the app gives the timers.

At rest nothing runs but a slow timer. An X event that changed a window, an animation, an open menu or a pressed mouse
button starts the fast timer; it stops by itself as soon as there is nothing left to follow.
"""
import time
import traceback

FAST_MS = 30        # while something is going on: the pace of the old fixed timer
REST_S = 30.0       # at rest, a check of the windows runs this often all the same: finds a change that came without an event


class Pacer:
    """Runs ``step()`` every ``fast_ms`` while ``busy()`` says so. ``slow`` is for a slow timer of the caller (once a
    second): it takes one step, so that the pointer is still looked at when no event came.

    ``add_timer(ms, fn)`` starts a timer that calls ``fn`` again and again until it returns False (GLib.timeout_add).
    ``wake()`` starts the fast timer; whoever knows that something began calls it. It stops by itself."""

    def __init__(self, step, busy, add_timer, fast_ms=FAST_MS):
        self._step, self._busy, self._add_timer = step, busy, add_timer
        self.fast_ms = fast_ms
        self.fast = False               # the fast timer runs
        self._stepping = False

    def wake(self, now=False):
        """Start the fast timer if it does not run. ``now``: also take the first step at once, not ``fast_ms`` later.
        Only for a caller that is not in the middle of other work (the step looks at every window)."""
        if self.fast:
            return
        self.fast = True
        self._add_timer(self.fast_ms, self._fast)
        if now:
            self._run()

    def _run(self):
        if self._stepping:
            return
        self._stepping = True
        try:
            self._step()
        except Exception:               # a bug in one step must not stop the timers
            traceback.print_exc()
        finally:
            self._stepping = False

    def _is_busy(self):
        try:
            return bool(self._busy())
        except Exception:
            traceback.print_exc()
            return False                # the slow timer asks again

    def _fast(self):
        self._run()
        self.fast = self._is_busy()
        return self.fast

    def slow(self):
        if not self.fast:               # the fast timer takes the steps while it runs
            self._run()
            if self._is_busy():
                self.wake()
        return True


class Chores:
    """Checks of the windows. ``serial()`` is a number that goes up when a window changed (``XWM.geometry_serial``).
    A check that has not run since such a change is owed (see ``pending``) and runs at most once per ``every`` seconds;
    so does one whose own ``owed()`` says it has work. Otherwise a check runs once per ``rest_s`` seconds only."""

    def __init__(self, serial, rest_s=REST_S, clock=time.monotonic):
        self._serial, self._clock, self.rest_s = serial, clock, rest_s
        self._chores = []               # [every, fn, owed, time of the last run, serial at the last run]

    def add(self, every, fn, owed=None):
        self._chores.append([every, fn, owed, None, None])

    def run_due(self):
        for chore in self._chores:
            every, fn, owed, at, seen = chore
            now, serial = self._clock(), self._serial()
            wanted = seen != serial or (owed is not None and owed())
            if at is None or now - at >= (every if wanted else self.rest_s):
                chore[3], chore[4] = now, serial            # taken before the check: what it changes itself is seen next
                fn()

    def pending(self):
        serial = self._serial()
        return any(chore[4] != serial for chore in self._chores)
