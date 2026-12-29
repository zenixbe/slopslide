"""Issue #30: the fast timer runs only while something goes on, and the checks of the windows run only when owed."""
from sdesk.pace import Chores, Pacer


class Timers:
    """Stands in for GLib.timeout_add: keeps the timers, ``fire`` runs them once and drops the ones that return False."""

    def __init__(self):
        self.timers = []

    def add(self, ms, fn):
        self.timers.append((ms, fn))

    def fire(self):
        self.timers = [(ms, fn) for ms, fn in self.timers if fn()]


def make(busy=False):
    t, log, state = Timers(), [], {"busy": busy}
    return Pacer(lambda: log.append("step"), lambda: state["busy"], t.add), t, log, state


def test_at_rest_no_fast_timer_runs():
    p, t, log, _ = make()
    assert t.timers == [] and not p.fast


def test_wake_starts_one_fast_timer_and_it_stops_when_nothing_is_left():
    p, t, log, state = make(busy=True)
    p.wake()
    p.wake()                                        # already running: no second timer
    assert [ms for ms, _ in t.timers] == [30] and p.fast
    assert log == []                                # the first step comes with the timer
    t.fire(); t.fire()
    assert log == ["step", "step"] and len(t.timers) == 1
    state["busy"] = False
    t.fire()                                        # takes its step, finds nothing left to follow, stops
    assert log == ["step"] * 3 and t.timers == [] and not p.fast


def test_wake_starts_the_fast_timer_again_after_it_stopped():
    p, t, log, state = make()
    p.wake()
    t.fire()
    assert t.timers == []
    state["busy"] = True
    p.wake()
    assert len(t.timers) == 1 and p.fast


def test_wake_now_takes_the_first_step_at_once():
    p, t, log, _ = make()
    p.wake(now=True)
    assert log == ["step"] and len(t.timers) == 1
    p.wake(now=True)                                # the timer runs: it takes the steps
    assert log == ["step"]


def test_the_slow_timer_takes_one_step_at_rest_and_starts_nothing():
    p, t, log, _ = make()
    assert p.slow() is True                         # it keeps running
    assert log == ["step"] and t.timers == []


def test_the_slow_timer_starts_the_fast_timer_when_it_finds_work():
    p, t, log, state = make(busy=True)
    p.slow()
    assert log == ["step"] and len(t.timers) == 1 and p.fast
    p.slow()                                        # the fast timer runs: the slow one leaves the steps to it
    assert log == ["step"]


def test_a_failing_step_does_not_stop_the_timers(capsys):
    t, state = Timers(), {"busy": True}

    def step():
        raise RuntimeError("one bad frame")
    p = Pacer(step, lambda: state["busy"], t.add)
    p.wake()
    t.fire()
    assert len(t.timers) == 1 and p.fast
    assert p.slow() is True
    assert "one bad frame" in capsys.readouterr().err


def test_a_failing_busy_check_stops_the_fast_timer_only(capsys):
    t = Timers()

    def busy():
        raise RuntimeError("cannot tell")
    p = Pacer(lambda: None, busy, t.add)
    p.wake()
    t.fire()
    assert t.timers == [] and not p.fast            # the slow timer asks again
    assert p.slow() is True
    capsys.readouterr()


def test_a_wake_from_inside_a_step_does_not_step_again():
    t, log = Timers(), []
    p = Pacer(lambda: (log.append("step"), p.wake(now=True)), lambda: False, t.add)
    p.slow()                                        # the step itself asks for the fast timer (e.g. a layout started)
    assert log == ["step"] and len(t.timers) == 1


# ------------------------------------------------------------------ the checks of the windows
def chores():
    clock, serial, runs = [100.0], [0], []
    c = Chores(lambda: serial[0], rest_s=30.0, clock=lambda: clock[0])
    return c, clock, serial, runs


def test_every_check_runs_once_at_the_start_and_then_nothing_is_owed():
    c, clock, serial, runs = chores()
    c.add(0.12, lambda: runs.append("a"))
    c.add(0.6, lambda: runs.append("b"))
    assert c.pending()
    c.run_due()
    assert runs == ["a", "b"] and not c.pending()


def test_at_rest_a_check_runs_only_once_per_rest_interval():
    c, clock, serial, runs = chores()
    c.add(0.12, lambda: runs.append("a"))
    c.run_due()
    for _ in range(29):
        clock[0] += 1.0
        c.run_due()
    assert runs == ["a"]
    clock[0] += 1.1
    c.run_due()
    assert runs == ["a", "a"]                       # finds a change that came without an event


def test_after_a_change_each_check_is_owed_and_runs_at_its_own_pace():
    c, clock, serial, runs = chores()
    c.add(0.12, lambda: runs.append("a"))
    c.add(0.6, lambda: runs.append("b"))
    c.run_due()
    del runs[:]
    clock[0] += 0.2
    serial[0] += 1                                  # a window changed
    assert c.pending()
    c.run_due()
    assert runs == ["a"] and c.pending()            # "b" ran 0.2 s ago: not yet, but still owed
    clock[0] += 0.45
    c.run_due()
    assert runs == ["a", "b"] and not c.pending()   # "a" has seen the change already: it does not run again


def test_a_change_made_by_a_check_itself_is_owed_again():
    c, clock, serial, runs = chores()
    c.add(0.12, lambda: serial.__setitem__(0, serial[0] + 1) if not runs else None)
    c.add(0.12, lambda: runs.append("b"))
    c.run_due()                                     # the first check moves a window
    assert c.pending()
    clock[0] += 0.2
    c.run_due()
    assert not c.pending()


def test_a_check_with_work_of_its_own_runs_at_its_pace_without_a_change():
    c, clock, serial, runs = chores()
    owed = [True]
    c.add(0.12, lambda: runs.append("a"), owed=lambda: owed[0])
    c.run_due()
    clock[0] += 0.05
    c.run_due()
    assert runs == ["a"]                            # not faster than its interval
    clock[0] += 0.1
    c.run_due()
    assert runs == ["a", "a"]
    owed[0] = False
    clock[0] += 5
    c.run_due()
    assert runs == ["a", "a"]
