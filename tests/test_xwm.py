"""XWM.place_many sends the move route that KWin does not clamp (issue #26), without a real X server."""
from sdesk.layout import Rect
from sdesk.xwm import XWM


class _Root:
    def __init__(self):
        self.sent = []

    def send_event(self, ev, event_mask=0):
        self.sent.append(ev)


class _Display:
    flushed = 0

    def flush(self):
        self.flushed += 1


def _xwm(extents):
    x = XWM.__new__(XWM)                                    # no display connection
    x.d, x.root = _Display(), _Root()
    x.win = lambda wid: wid
    x.atom = lambda name: {"_NET_MOVERESIZE_WINDOW": 77}[name]
    x._frame_extents = lambda w: extents.get(w, (0, 0, 0, 0))
    return x


def test_place_many_uses_net_moveresize_window_as_pager_and_keeps_negative_x():
    x = _xwm({5: (2, 2, 30, 2)})
    x.place_many([(5, Rect(-662, 40, 364, 934)), (6, Rect(-302, 40, 1100, 900))])
    assert x.d.flushed == 1                                 # one batch: parent and attached window move together
    (e5, e6) = x.root.sent
    assert e5.client_type == 77 and e5.window == 5
    flags, ex, ey, ew, eh = e5.data[1]
    assert flags >> 12 & 0xF == 2                           # source indication 2 = pager: KWin does not clamp it
    assert flags & 0xF00 == 0xF00 and flags & 0xFF == 1     # x, y, width, height given; NorthWest gravity
    assert ex - (1 << 32) == -662 and ey == 40              # negative x is sent as is (two's complement), not clamped
    assert (ew, eh) == (360, 902)                           # outer frame minus _NET_FRAME_EXTENTS
    assert e6.data[1][1] - (1 << 32) == -302


# ------------------------------------------------------- issue #2: scans of the window list are cached
from types import SimpleNamespace  # noqa: E402

from Xlib import X  # noqa: E402

from sdesk import xwm as xwm_mod  # noqa: E402

NAMES = {1: "_NET_WM_STATE", 2: "_NET_WM_NAME", 3: "_NET_CLIENT_LIST", 4: "_NET_WM_USER_TIME"}


class _EventDisplay:
    def __init__(self):
        self.events, self.name_calls = [], 0

    def pending_events(self): return len(self.events)
    def next_event(self): return self.events.pop(0)

    def get_atom_name(self, atom):
        self.name_calls += 1
        return NAMES[atom]


def _event_xwm():
    x = XWM.__new__(XWM)
    x.d, x.root = _EventDisplay(), SimpleNamespace(id=1000)
    x._watched, x._tracked, x._geo_serial, x._scans, x._atom_names = {5}, {5, 6}, 0, {}, {}
    x._zone_idx, x._keys, x._root_seen = {}, {}, {}
    x.fired = []
    x.on_clients = lambda: x.fired.append("clients")
    x.on_active = x.on_workarea = lambda: None
    x.on_title = lambda wid: x.fired.append(("title", wid))
    return x


def _prop(window, atom):
    return SimpleNamespace(type=X.PropertyNotify, window=SimpleNamespace(id=window), atom=atom)


def test_a_scan_is_reused_until_a_window_changes(monkeypatch):
    clock = [50.0]
    monkeypatch.setattr(xwm_mod.time, "monotonic", lambda: clock[0])
    x, calls = _event_xwm(), []
    scan = lambda: x._scan("gap", frozenset({5}), lambda: calls.append(1) or ["result"])   # noqa: E731
    assert scan() == ["result"] and scan() == ["result"] and len(calls) == 1
    x.d.events.append(SimpleNamespace(type=X.ConfigureNotify, window=SimpleNamespace(id=6)))   # a window moved or resized
    x.pump()
    scan()
    assert len(calls) == 2
    for ev in (X.MapNotify, X.UnmapNotify):                 # appeared / went away
        x.d.events.append(SimpleNamespace(type=ev, window=SimpleNamespace(id=6)))
        x.pump()
        scan()
    assert len(calls) == 4
    x.d.events.append(_prop(6, 1))                          # its state changed (e.g. no longer always on top)
    x.pump()
    scan()
    assert len(calls) == 5
    x.d.events.append(_prop(1000, 3))                       # the window list changed
    x.pump()
    scan()
    assert len(calls) == 6
    x.d.events.append(_prop(6, 4))                          # a property no scan reads: still valid
    x.pump()
    scan()
    assert len(calls) == 6


def test_a_scan_is_read_again_for_another_strip_and_after_a_while(monkeypatch):
    clock = [50.0]
    monkeypatch.setattr(xwm_mod.time, "monotonic", lambda: clock[0])
    x, calls = _event_xwm(), []
    x._scan("gap", frozenset({5}), lambda: calls.append(1))
    x._scan("gap", frozenset({5, 7}), lambda: calls.append(1))          # the strip has another window now
    assert len(calls) == 2
    clock[0] += xwm_mod.RESCAN_S + 0.1                                  # a change without an event is found by then
    x._scan("gap", frozenset({5, 7}), lambda: calls.append(1))
    assert len(calls) == 3


def test_marking_an_attached_window_makes_the_sidebar_scan_stale():
    x = _event_xwm()
    x._attached_marked, x._manager_set = set(), True
    x.win = lambda wid: SimpleNamespace(change_property=lambda *a, **k: None)
    x.atom = lambda name: 1
    x.d.flush = lambda: None
    before = x.geometry_serial()
    x.mark_attached({6})
    assert x.geometry_serial() > before


def test_only_watched_windows_ask_for_a_new_window_list_or_title():
    x = _event_xwm()
    x.d.events += [_prop(6, 1), _prop(6, 2)]                # tracked for the cache only (e.g. the sidebar)
    x.pump()
    assert x.fired == []
    x.d.events += [_prop(5, 1), _prop(5, 2)]                # a window of the strip
    x.pump()
    assert x.fired == ["clients", ("title", 5)]


def test_atom_names_are_asked_once():
    x = _event_xwm()
    x.d.events += [_prop(5, 2), _prop(5, 2), _prop(5, 2)]
    x.pump()
    assert x.d.name_calls == 1


def test_a_workarea_written_again_unchanged_is_ignored():
    """kwin writes _NET_WORKAREA again each time a gap window maps: that must not start a new layout (endless loop)."""
    x = _event_xwm()
    NAMES[77] = "_NET_WORKAREA"
    area = [0, 0, 5120, 1380]
    x._cardinals = lambda window, name: list(area)
    x.on_workarea = lambda: x.fired.append("workarea")
    x.d.events += [_prop(1000, 77)]
    x.pump()                                               # the first value: a real change
    serial = x.geometry_serial()
    x.d.events += [_prop(1000, 77), _prop(1000, 77)]
    x.pump()                                               # the same value again
    assert x.fired == ["workarea"] and x.geometry_serial() == serial
    area[3] = 1300
    x.d.events += [_prop(1000, 77)]
    x.pump()
    assert x.fired == ["workarea", "workarea"] and x.geometry_serial() > serial


def test_events_that_python_xlib_read_already_are_reported():
    """Issue #30: events read while a request waited for its answer never make the socket readable again."""
    x = XWM.__new__(XWM)
    x.d = SimpleNamespace(display=SimpleNamespace(event_queue=[]))
    assert x.events_queued() is False
    x.d.display.event_queue.append(object())
    assert x.events_queued() is True
    x.d = SimpleNamespace(display=SimpleNamespace(), pending_events=lambda: 2)      # a python-xlib without that list
    assert x.events_queued() is True
