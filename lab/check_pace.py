"""Lab check of issue #30: one xdotool script to compare two versions of sdesk, at rest and in use.

    lab/start_lab.sh && . /tmp/sdesk-lab/env
    .venv/bin/python lab/check_pace.py <checkout of sdesk> <out.json> [measure|behave|all]

measure: how often the main thread wakes per second (10 s, twice) and its CPU (top, 20 s), with and without a "working"
badge. behave: drag to reorder, resize by the border and from a gap, auto-scroll, Super+wheel, the menu and the Toggl
card closing on a click outside, an attached window, and how fast the strip follows the sidebar. Run it for a checkout
of the old code and of the new code and compare the two files.

Starts and stops its own windows and its own sdesk in the lab; refuses to run outside one. Needs xdotool."""
import json
import os
import subprocess
import sys
import time

from Xlib import X, display

CODE, OUT, MODE = sys.argv[1], sys.argv[2], (sys.argv[3] if len(sys.argv) > 3 else "all")
PY = sys.executable
LAB = os.environ.get("LAB", "")
if not LAB or os.environ.get("XDG_RUNTIME_DIR") != os.path.join(LAB, "run"):
    sys.exit("check_pace: not in a lab; run lab/start_lab.sh and source its env first")
LOG = os.path.join(LAB, "check-sdesk.log")
sys.path.insert(0, CODE)
from sdesk import ipc  # noqa: E402

d = display.Display()
root = d.screen().root
procs = []
res = {}
TITLES = ["T3 Code", "Alpha", "Bravo", "Charlie", "Delta", "Echo"]


def spawn(*args, log=None):
    out = open(log, "w") if log else subprocess.DEVNULL
    p = subprocess.Popen([PY, *args], stdout=out, stderr=subprocess.STDOUT, cwd=CODE)
    procs.append(p)
    return p


def xdo(*a):
    subprocess.run(["xdotool", *map(str, a)], check=False)


def clients():
    p = root.get_full_property(d.intern_atom("_NET_CLIENT_LIST"), X.AnyPropertyType)
    return list(p.value) if p else []


def title(w):
    for name in ("_NET_WM_NAME", "WM_NAME"):
        try:
            p = w.get_full_property(d.intern_atom(name), X.AnyPropertyType)
        except Exception:
            return ""
        if p:
            return p.value.decode("utf-8", "replace") if isinstance(p.value, bytes) else str(p.value)
    return ""


def find(name):
    for xid in clients():
        w = d.create_resource_object("window", xid)
        if title(w) == name:
            return w
    return None


def frame(name):
    w = find(name)
    if w is None:
        return None
    try:
        g = w.get_geometry()
        o = root.translate_coords(w, 0, 0)
        ext = w.get_full_property(d.intern_atom("_NET_FRAME_EXTENTS"), X.AnyPropertyType)
        l, r, t, b = list(ext.value[:4]) if ext else (0, 0, 0, 0)
        return [o.x - l, o.y - t, g.width + l + r, g.height + t + b]
    except Exception:
        return None


def frames():
    return {t: frame(t) for t in TITLES}


def viewable(name):
    w = find(name)
    try:
        return bool(w) and w.get_attributes().map_state == X.IsViewable
    except Exception:
        return False


def order():
    return [w["title"] for w in ipc.request({"cmd": "windows"})["windows"]]


def glide(x0, y0, x1, y1, steps=20, pace=0.02):
    for i in range(1, steps + 1):
        xdo("mousemove", int(x0 + (x1 - x0) * i / steps), int(y0 + (y1 - y0) * i / steps))
        time.sleep(pace)


def settle(s=1.3):
    time.sleep(s)


def wait_change(read, before, timeout=3.0):
    """Seconds until read() differs from ``before`` (None: it never did)."""
    t0 = time.monotonic()
    while time.monotonic() - t0 < timeout:
        if read() != before:
            return round(time.monotonic() - t0, 3)
        time.sleep(0.01)
    return None


def start_sdesk(*extra):
    p = spawn(os.path.join(CODE, "lab/demo_cpu.py"), "--sound", "off", "--battery", "off", *extra, log=LOG)
    time.sleep(5)
    return p


def stop(p):
    p.terminate()
    try:
        p.wait(8)
    except subprocess.TimeoutExpired:
        p.kill()
    procs.remove(p)
    time.sleep(1.5)


def wakeups(pid, seconds=10):
    def read():
        with open(f"/proc/{pid}/task/{pid}/status") as f:
            return int(next(l for l in f if l.startswith("voluntary_ctxt_switches")).split()[1])
    a = read()
    time.sleep(seconds)
    return round((read() - a) / seconds, 1)


def cpu(pid):
    out = subprocess.run(["top", "-b", "-d", "20", "-n", "2", "-p", str(pid)], capture_output=True, text=True).stdout
    line = [l for l in out.splitlines() if l.strip().startswith(str(pid))][-1].split()
    return float(line[8].replace(",", "."))


def measure(label, *extra):
    p = start_sdesk(*extra)
    xdo("mousemove", 2000, 700)
    time.sleep(12)                                   # start-up work is over
    res[label] = {"wakeups_per_s": [wakeups(p.pid), wakeups(p.pid)], "cpu_percent_20s": cpu(p.pid)}
    print(label, res[label], flush=True)
    stop(p)


def behave():
    p = start_sdesk()
    tree = spawn(os.path.join(CODE, "lab/demo_attached.py"), "bravo")
    time.sleep(3)
    r = res["behaviour"] = {}
    r["start_order"] = order()
    f = frames()
    r["start_frames"] = f
    on = [t for t in order() if f[t] and 0 <= f[t][0] and f[t][0] + f[t][2] < 4700]      # fully on screen

    # 1. drag a window by its title bar past its right neighbour
    a, b = on[0], on[1]
    fa, fb = f[a], f[b]
    x0, y0 = fa[0] + fa[2] // 2, fa[1] + 12
    xdo("mousemove", x0, y0); time.sleep(0.2); xdo("mousedown", 1)
    glide(x0, y0, fb[0] + fb[2] // 2 + 200, y0 + 5)
    time.sleep(0.4)
    r["drag_mid_order_preview"] = frames()[b][0] < fb[0]          # the neighbour already made room
    xdo("mouseup", 1); settle()
    r["drag_reorder"] = {"dragged": a, "past": b, "order_after": order()}
    f = frames()

    # 2. resize by the right border of the window
    on = [t for t in order() if f[t] and 0 <= f[t][0] and f[t][0] + f[t][2] < 4400]
    a = on[0]; nxt = order()[order().index(a) + 1]
    fa, fn = f[a], f[nxt]
    x0, y0 = fa[0] + fa[2] - 1, fa[1] + fa[3] // 2
    xdo("mousemove", x0, y0); time.sleep(0.2); xdo("mousedown", 1)
    glide(x0, y0, x0 + 200, y0)
    time.sleep(0.4)
    mid = frames()
    xdo("mouseup", 1); settle()
    f2 = frames()
    r["resize_border"] = {"window": a, "dw_mid": mid[a][2] - fa[2], "neighbour_dx_mid": mid[nxt][0] - fn[0],
                          "dw_end": f2[a][2] - fa[2], "neighbour_dx_end": f2[nxt][0] - fn[0]}
    f = f2

    # 3. resize from the click zone (the gap right of the window)
    fa, fn = f[a], f[nxt]
    x0, y0 = fa[0] + fa[2] + 12, fa[1] + fa[3] // 2
    xdo("mousemove", x0, y0); time.sleep(0.3); xdo("mousedown", 1)
    glide(x0, y0, x0 - 150, y0)
    time.sleep(0.4)
    mid = frames()
    xdo("mouseup", 1); settle()
    f2 = frames()
    r["resize_zone"] = {"window": a, "dw_mid": mid[a][2] - fa[2], "neighbour_dx_mid": mid[nxt][0] - fn[0],
                        "dw_end": f2[a][2] - fa[2], "neighbour_dx_end": f2[nxt][0] - fn[0]}
    f = f2

    # 4. auto-scroll: hold a dragged window at the right screen edge
    first = order()[0]
    fa = f[a]
    x0, y0 = fa[0] + fa[2] // 2, fa[1] + 12
    xdo("mousemove", x0, y0); time.sleep(0.2); xdo("mousedown", 1)
    glide(x0, y0, 4720, y0 + 5, steps=30)
    others = [t for t in TITLES if t != a]
    read = lambda: sum(frames()[t][0] for t in others)          # noqa: E731
    s0 = read()
    time.sleep(0.6)
    s1 = read()
    time.sleep(0.6)
    s2 = read()
    time.sleep(1.5)
    s3 = read()
    xdo("mouseup", 1); settle()
    r["auto_scroll"] = {"sum_of_other_x": [s0, s1, s2, s3], "scrolled": s2 < s0, "order_after": order()}

    # 5. Super + wheel
    f = frames()
    xdo("mousemove", 2000, 700)
    xdo("keydown", "super"); xdo("click", 4); xdo("click", 4); xdo("click", 4); xdo("keyup", "super"); settle()
    f2 = frames()
    r["super_scroll_dx"] = {t: f2[t][0] - f[t][0] for t in TITLES if f[t] and f2[t]}

    # 6. menu: right-click in a gap, then click outside it (on the root window, so no focus change closes it)
    f = frames()
    on = [t for t in order() if f[t] and 100 <= f[t][0] and f[t][0] + f[t][2] < 4400]
    a = on[0]
    xdo("mousemove", f[a][0] + f[a][2] + 12, 600); time.sleep(0.3); xdo("click", 3); time.sleep(0.8)
    opened = viewable("sdesk menu")
    xdo("mousemove", 150, 1428); time.sleep(0.2)
    xdo("mousedown", 1)
    lat = wait_change(lambda: viewable("sdesk menu"), True)
    xdo("mouseup", 1); settle()
    r["menu"] = {"opened": opened, "closed_after_s": lat}

    # 7. Toggl card: Super+T opens it, a click outside closes it
    xdo("key", "super+t"); time.sleep(1.0)
    opened = viewable("sdesk toggl")
    xdo("mousemove", 150, 1428); time.sleep(0.2)
    xdo("mousedown", 1)
    lat = wait_change(lambda: viewable("sdesk toggl"), True)
    xdo("mouseup", 1); settle()
    r["toggl_card"] = {"opened": opened, "closed_after_s": lat}

    # 8. attached window: flush against its parent at rest, while the parent is dragged, after a scroll
    def offset():
        fp, ft = frame("Bravo"), frame("tasktree stand-in")
        return None if not fp or not ft else fp[0] - (ft[0] + ft[2])
    att = {"rest": offset()}
    ipc.request({"cmd": "focus", "wid": next(w["wid"] for w in ipc.request({"cmd": "windows"})["windows"] if w["title"] == "Bravo")})
    settle()
    att["after_focus"] = offset()
    fb = frame("Bravo")
    x0, y0 = fb[0] + fb[2] // 2, fb[1] + 12
    xdo("mousemove", x0, y0); time.sleep(0.2); xdo("mousedown", 1)
    glide(x0, y0, x0 + 120, y0 + 3, steps=12)
    time.sleep(0.4)
    att["while_dragged"] = offset()
    att["parent_moved_px"] = frame("Bravo")[0] - fb[0]
    xdo("mouseup", 1); settle()
    att["after_drop"] = offset()
    r["attached"] = att

    # 9. sidebar: wider, narrower (5 times), gone, back; how long until the strip follows
    # 8b. press on a title bar, hold still for 2.5 s, only then drag (and drop it back where it was)
    to_end_early = None
    f = frames()
    on = [t for t in order() if f[t] and 100 <= f[t][0] and f[t][0] + f[t][2] < 3400 and t != "Bravo"]
    a = on[0]; nxt = order()[order().index(a) + 1]
    fa, fn = f[a], f[nxt]
    x0, y0 = fa[0] + fa[2] // 2, fa[1] + 12
    before = order()
    xdo("mousemove", x0, y0); time.sleep(0.2); xdo("mousedown", 1)
    time.sleep(2.5)
    glide(x0, y0, fn[0] + fn[2] // 2 + 200, y0 + 5)
    lat = wait_change(lambda: frames()[nxt][0] < fn[0], False, timeout=1.5)
    xdo("mouseup", 1); settle()
    r["drag_after_hold"] = {"dragged": a, "neighbour_made_room_within_s": lat, "reordered": order() != before}

    def to_end(button):
        xdo("mousemove", 2000, 700)
        xdo("keydown", "super")
        for _ in range(14):
            xdo("click", button)
        xdo("keyup", "super"); settle(2)

    side = find("LLM usage")

    def set_side(w):
        side.configure(x=5120 - w, y=0, width=w, height=1440); d.sync()

    lat = []
    for i in range(5):                              # at the left end of the strip, a wider sidebar moves the windows
        to_end(4)
        time.sleep(0.137 * i)                       # not in step with any timer
        before = frames()
        set_side(500)
        lat.append(wait_change(frames, before))
        settle(1.5)
        set_side(356); settle(1.5)
    r["sidebar_wider_latency_s"] = lat
    to_end(5)                                       # at the right end, more room moves them
    before = frames()
    sidebar_proc.terminate(); sidebar_proc.wait(5); procs.remove(sidebar_proc)
    r["sidebar_gone_latency_s"] = wait_change(frames, before)
    settle(2)
    to_end(4)
    before = frames()
    t0 = time.monotonic()
    spawn(os.path.join(CODE, "lab/demo_sidebar.py"))
    while find("LLM usage") is None and time.monotonic() - t0 < 5:
        time.sleep(0.005)
    r["sidebar_back_latency_s"] = wait_change(frames, before, timeout=6)     # from the moment it is in the window list
    settle(2)
    r["end_order"] = order()
    r["sdesk_alive"] = p.poll() is None
    with open(LOG) as fh:
        r["traceback_in_log"] = "Traceback" in fh.read()
    stop(p)


try:
    for i, t in enumerate(TITLES):
        spawn(os.path.join(CODE, "lab/demo_window.py"), t, "com.t3tools.t3code" if i == 0 else t.lower(), "3b6ea5")
        time.sleep(0.4)
    sidebar_proc = spawn(os.path.join(CODE, "lab/demo_sidebar.py"))
    time.sleep(2)
    if MODE in ("measure", "all"):
        measure("rest_timer_and_badge")                              # the scenario of lab/demo_cpu.py
        measure("rest_no_badge", "--threads", "off")                 # nothing moves, no badge spins (the timer still counts)
    if MODE in ("behave", "all"):
        behave()
finally:
    for p in procs:
        p.terminate()
    for p in procs:
        try:
            p.wait(5)
        except subprocess.TimeoutExpired:
            p.kill()
    json.dump(res, open(OUT, "w"), indent=1)
    print(json.dumps(res, indent=1))
