# SlopSlide in detail

The full reference: every option, how it works, what survives a crash. The short version with videos is the [README](../README.md).
The Python package and the command are called `sdesk`.

Windows never stack: they sit side by side in one horizontal strip with margins, and you scroll
along it. A custom taskbar mirrors the strip, one button per window.

    ./run.sh            # start (switches Deepin's own dock off while running)
    Ctrl+C              # stop: every window goes back where it was, dock comes back

The desktop icon (`launcher/install.sh`) and `sdesk-toggle` start the same command and add your own options from
`~/.config/sdesk/args` (or `$XDG_CONFIG_HOME/sdesk/args`): shell-style words on any number of lines, `#` starts a comment.

    mkdir -p ~/.config/sdesk && echo '--sound-match logitech' > ~/.config/sdesk/args

| You do | What happens |
|---|---|
| **Super + mouse wheel** | scroll the desktop left/right (plain wheel and Ctrl+wheel stay untouched, so apps keep working). You can scroll until the first or last window is in the middle of the screen |
| drag a window by its titlebar | siblings slide aside and a blue outline shows the drop slot; release to reorder. Dragging near the screen edge auto-scrolls |
| drag a taskbar button | the box lifts out as a tilted, glass-like ghost (frosted over what is under it), a gap glides to the drop spot, the desktop previews the same drop; release to reorder. Order of buttons == order of windows, always |
| click a taskbar item | focuses the window and centres it. Clicking the item that is already active (highlighted and focused) minimises it; click again to bring it back |
| resize a window (any edge) | the width is remembered; neighbours are pushed along and keep their gap. The height always snaps back: every window has the same one |
| drag the gap between two windows | resizes the window left of it (the ones to the right are pushed along), with a double-arrow cursor. Works for every window, also those without a border of their own (Chrome, Electron apps); the margin before the first window resizes it from the left |
| click a taskbar button | focus the window and **centre** it on the screen, even the first or last one (then there is simply empty desktop on one side) |
| **right-click a taskbar button** | menu: **Close** (asks nicely, like the × button) or **Force Quit** (kills the whole application, so all of its windows go, and unsaved work is lost; the menu says how many) |
| middle-click a taskbar button | close the window |
| minimise a window, or *Show Desktop* | its button stays (dimmed) and keeps its place in the order; its slot closes up. Click the button to bring it back exactly where it was. When *every* window is hidden nothing is moved, so it all returns as it was |
| **right-click between two windows** (the gap), or just outside the first/last window | menu to add a window at exactly that spot: the slot opens, the app launches, its window lands in it |
| **right-click between two taskbar buttons**, or click the **+** at the end | same menu, anchored above the bar |
| open a new window / new instance any other way | appears right of the focused window and gets its own button |

Each window — also several of the same app — is its own button, so button order always equals window order.
The taskbar is just a row of separate glass boxes (no wrapper, no background), centred and only as wide as its boxes;
each box is as long as its title (up to a cap). Only the focused window's box is highlighted (teal), by colour only: a box
never changes size when it becomes active or is minimised.

Everything on it is animated, so nothing changes size suddenly: widths ease (a new title, a window opening or closing),
hover and active colours fade, and when you drag a box it is lifted out as a tilted ghost that follows the pointer while
a gap of its own size glides to wherever it would land, with the neighbours sliding aside. Dropping puts it into the gap
without a single pixel jumping. The bar floats 8px above the screen edge (`--bar-gap`).

### Window effects (compositor) and the glass

sdesk has two looks and picks one automatically, also when you switch Deepin's window effects ("best visuals" etc.) on or
off while it runs (the bar rebuilds itself, the log says so):

* **Compositor on:** the bar window has an alpha channel. The gaps between boxes are really transparent, the boxes are
  translucent, kwin's blur effect frosts what is behind each box (`_KDE_NET_WM_BLUR_BEHIND_REGION`, rounded like the boxes),
  and the tilted drag ghost is translucent and blurred too. The alpha channel is also what keeps Deepin's compositor from
  drawing its 1px outline around the bar: it outlines every *opaque* window, and an opaque full-width bar showed up as
  full-width lines above and below the boxes.
* **No compositor:** nothing can be see-through, so the bar paints a copy of the wallpaper behind it: sharp between the
  boxes (so they look transparent) and blurred inside them (the glass), plus a flat tint and a thin light edge (no gradients).
  The copy is taken 2.5 s after start, once the windows have settled above the bar. If you change the wallpaper, refresh it
  with `kill -USR1 $(cat /tmp/sdesk/sdesk.pid)`.

## Launcher integration

A key-driven launcher (tap Super: search apps, switch windows) talks to sdesk over a
small local control socket, `$XDG_RUNTIME_DIR/sdesk.sock` (mode 0600, same user only): it lists the windows in strip order
and asks sdesk to focus *and centre* one. With sdesk running Deepin's own launcher is gone, so such a launcher (or the add-window menu) is how you start apps.

## If something goes wrong (and what survives a reboot)

**Nothing sdesk does survives a reboot or logout.** It is never started automatically, it does not edit any Deepin or kwin
configuration, and its one system-level change (starting `dde-shell` without its dock) is a temporary override kept in
`/run/user/<uid>/` (tmpfs). So a reboot always gives you a normal Deepin desktop, whatever happened before.

While it runs:

* **Normal exit** (Ctrl+C, `kill`, closing the terminal, logout): windows go back to where they were, the dock comes back.
  During a logout or reboot it does this without waiting on anything, so it cannot delay shutdown.
* **Why it stopped:** every stop adds one timestamped line to `/run/user/<uid>/sdesk/sdesk.log`: the signal with the
  sender's pid and command line (and its parent), `stop via launcher`, `sdesk --restore`, or the guardian's restore. The
  start line names the cgroup: the launcher starts sdesk in its own systemd scope, because a stop of the scope it was
  started from (a terminal, an agent session) sends SIGTERM to sdesk too.
* **Crash, `kill -9`, out-of-memory kill:** a tiny independent *guardian* process (started with sdesk) notices within a
  second and puts every window back and brings the dock back. Window positions are kept in `/run/user/<uid>/sdesk/`.
* **Panic button**, from any terminal (also if the guardian itself is gone):

      cd /path/to/slopslide && ./run.sh --restore

  It stops sdesk (only processes started as `python -m sdesk` with the same `XDG_RUNTIME_DIR` and `DISPLAY`, so a lab
  never stops the real one; never an editor or terminal that merely mentions the name),
  moves every window back where it was and restores the dock. Without a terminal: log out and in, or reboot.

### What happens to Deepin's dock

`./run.sh` starts `dde-shell` without its dock applet (`-d org.deepin.ds.dock`), through a temporary systemd override in
`$XDG_RUNTIME_DIR` that is removed when sdesk exits (and wiped at logout/reboot, so a crash can't make it permanent).
Starting and stopping sdesk therefore restarts dde-shell for a few seconds (notifications blink).
**The dock is more than a taskbar, so these go with it while sdesk runs:** the system tray area (clock, volume, network,
power/session menu), tray icons, and the app launcher / Super-key start menu (they are applets of the same panel).
Notifications keep working. Use a launcher or the add-window menu to start apps.
If you only want it out of the way, `.venv/bin/python -m sdesk --hide-dock` just sets it to "keep hidden" (it still
slides out at the bottom edge).

### The add-window menu

Keyboard driven: ↑↓ / j k / Ctrl+P N to move, Enter or 1–9 to pick, Esc or a click elsewhere to cancel.
Defaults are Chrome, File Manager and Terminal (only those that are installed). To change them create
`~/.config/sdesk/menu.json`:

    {"items": [
      {"title": "Chrome", "description": "New browser window", "exec": "google-chrome-stable --new-window", "icon": "google-chrome"},
      {"title": "File Manager", "description": "New file manager window", "exec": "dde-file-manager -n", "icon": "system-file-manager"}
    ]}

`exec` runs through the shell, so `a || b` fallbacks work. If the app never opens a window (for example it just
raised an existing one) the open slot closes by itself after 15 seconds.

## A floating sidebar on the right

If you keep a floating widget sidebar on the right edge (a widget panel, say), the windows use the area *left* of it:
the strip ends at the sidebar's left edge minus a small padding, windows centre on the middle of that area (the taskbar
does too), and windows parked on the right hide under the sidebar. sdesk finds the sidebar by itself (a mapped,
always-on-top *utility* window at the right edge that is tall and not huge; notification layers, ordinary windows and
sdesk's own parked windows never count) and looks again when a window changes (at most once per 0.6 s, and every 30 s at rest), so moving or resizing it just
works.

    ./run.sh --edge-padding 24          # more room between the windows and the sidebar (default 16)
    ./run.sh --right-edge 400           # use exactly 400px instead of detecting
    ./run.sh --right-edge off           # ignore it

**Contract with the sidebar's own code** (issue #6, llm-usage-sidebar#5). sdesk does not know the sidebar by name or
by `WM_CLASS`. A window is the sidebar only while all of these are true (`layout.find_sidebar_candidate`):

| What | Rule |
|---|---|
| `_NET_WM_WINDOW_TYPE` (first type) | `_NET_WM_WINDOW_TYPE_UTILITY` or `_NET_WM_WINDOW_TYPE_TOOLBAR` |
| Map state | mapped (viewable), and `_NET_WM_STATE` does not hold `_NET_WM_STATE_HIDDEN` |
| `_NET_WM_STATE` | holds `_NET_WM_STATE_ABOVE` or `_NET_WM_STATE_STAYS_ON_TOP` |
| Right edge of the window | at most 80 px from the right edge of the screen |
| Width | 120 px to 900 px |
| Height | at least 40% of the screen height |
| Listed | in `_NET_CLIENT_LIST`, not one of sdesk's own windows, and not a window that sdesk itself marked as attached (`_SDESK_ATTACHED`, see below) |

Position and size are those of the window with its frame (`XWM.frame_rect`). If several windows qualify, the one that reaches furthest left wins. A window that breaks one rule is no longer the
sidebar: the windows then use the full screen width again. In return sdesk keeps at least `--edge-padding` (16 px) free left
of the sidebar, covers the edge gap (with a compositor, unless `--edge-gap off`), and never moves, resizes or restacks the sidebar. The sidebar needs no property of
sdesk and no fixed width. In GTK terms it sets `set_type_hint(UTILITY)` and `set_keep_above(True)`. A change to one
of the rules above needs a change on both sides: llm-usage-sidebar#5 holds its side.

**Windows fold under a gap.** Windows never show under the sidebar: a click-through *dock-type* window holding a copy of
the wallpaper covers everything from one gap (default: the edge padding, 16px) left of the sidebar to the screen edge, fully
opaque and hard-edged. A window that slides right disappears under that edge, leaving a strip of wallpaper before the
sidebar; nothing shows through the gaps of a translucent or rounded sidebar either. The cover sits between the windows and
the sidebar (an override-redirect window would be painted above the sidebar, so it can't be that). It needs the compositor
("best visuals"); without it nothing is drawn and the windows simply stop at the sidebar. If the wallpaper can't be read
reliably, the cover is skipped rather than drawing a wrong colour.

    ./run.sh --edge-gap 32              # a wider gap (px)
    ./run.sh --edge-gap off             # no cover at all
    ./run.sh --edge-fade 64             # optional: a soft fade this wide left of the gap (off by default)

## Attached windows

A window that is **type UTILITY and transient for a strip window** (`WM_TRANSIENT_FOR`) is *attached* to that window, its
parent. The T3 task tree (`llm-usage-tasktree`) is one. sdesk then:

- moves it in the same X batch as its parent, on every animation frame, so it never lags behind;
- keeps its visible right edge on the parent's visible left edge (both windows' `_NET_FRAME_EXTENTS` and
  `_GTK_FRAME_EXTENTS` count), and gives it the parent's visible top and height. That holds at negative x too: while
  the parent still shows, the attached window stays flush even if it is completely off-screen to the left. Only when
  the parent is parked at the left screen edge does the attached window park there as well (issue #26);
- gives it no strip slot and no taskbar button, but keeps its width free left of the parent: the left neighbour never
  overlaps it;
- never hides or unmaps it. When the parent is minimised, sdesk leaves it alone (the window manager hides transients
  with their parent); it docks again when the parent comes back;
- keeps the gap click zones off it (issue #9).

Several attached windows of one parent stack to the left of each other. A UTILITY window that is not transient for a strip
window is not attached (and is never the floating sidebar on the right if it is attached).

**Contract with the attached window's own code** (issue #24, llm-usage-sidebar#53). While sdesk runs:

| Where | Property | Type | Value |
|---|---|---|---|
| root window | `_SDESK_ATTACHED_MANAGER` | CARDINAL/32 | pid of the running sdesk |
| each attached window | `_SDESK_ATTACHED` | CARDINAL/32 | `1` |

sdesk sets `_SDESK_ATTACHED_MANAGER` at start and `_SDESK_ATTACHED` as soon as a window becomes attached; it deletes
`_SDESK_ATTACHED` when the window stops being attached and both properties on a clean exit. If both are present and the
pid is alive, the attached window must not move or resize itself: sdesk does it. After a crash the root property can
stay behind with a dead pid: treat a dead pid as "no sdesk" and dock yourself again.

## Scrolling and centring

While the strip is narrower than the screen it sits centred as a whole. As soon as you scroll with the wheel or click a
taskbar button the strip may travel past its ends, so every window, including the first and last one, can be brought
to the exact middle of the screen. Windows that open on their own are only scrolled into view, not forced to the middle.

## Size of windows

A window that opens *after* sdesk has started is at most a third of the screen wide (`--new-width 0.25` for a quarter);
apps like the file manager or Chrome tend to open far wider. Windows that were already open keep their size, smaller new
windows keep their width, and you can still drag any window wider by hand: the cap only decides the initial size.

Every window gets the full height of the strip (a fixed height, whatever it opened with). Many apps put their own size
back a moment after opening, so sdesk checks about eight times a second and says the size again, a few times in a row. A
window that really cannot comply (a minimum or maximum size) is then taken as it is and the layout follows it. Heights you
set by hand are not remembered: all windows always share one height, so dragging a top or bottom edge snaps back (the width
you drag stays).

## Taskbar names, icons and forgotten windows

* **Names.** A box shows the program's name (from its desktop file: "Google Chrome", "Slack"). A file manager shows the
  folder instead ("smoor", "Home"), because there the folder tells two windows apart. A Chrome box shows the title of the
  tab it is showing, cut to 15 characters with an ellipsis ("Dashboard ‹ El…"). The tooltip always has the full title.
* **Chrome favicon.** A Chrome box shows the icon of the tab that window is showing. Chrome gives the window manager only its
  own logo, so sdesk looks the page up in your profile: the window title is the active tab's title, `History` gives that
  title's latest URL, `Favicons` gives the icon (read-only, never written; no restart or debug port needed). It is a good
  guess, not a certainty: two tabs with the same title show the icon of the one visited last, and a page too new for the
  history keeps Chrome's logo for a moment. Other Chrome-based programs and other profiles directories are not looked at.
* **Forgotten windows.** sdesk notes when a window was minimised (kept in `$XDG_RUNTIME_DIR/sdesk/minimized.json`, so a restart
  does not reset it). After 30 minutes its box shakes and lights up for a moment, then again every 5 minutes, until you
  bring it back or close it. "Show desktop" counts like any minimise.

        ./run.sh --nag-after 60 --nag-every 10      # 60 minutes, then every 10 minutes
        ./run.sh --nag-after 0                      # never shake

## Chrome tabs as a button group

With the **sdesk tabs** Chrome extension installed, a Chrome window's box becomes a group of buttons, one per tab: the page's
icon and its title (15 characters at most), thin dividers between them, the tab on screen lit. Click a tab button to switch to
that tab (the window also comes to the middle); click the lit one like any other box (focus, or minimise when it is the active
item). At most 5 tabs are shown: the one on screen plus the most recently used ones, in tab-strip order; the rest is a "+ 2"
button (a click on it acts on the window). Without the extension, or while Chrome is closed, a Chrome box is the single box
with the active tab, as before.

Why an extension: Chrome tells no other program which tabs it has, and since Chrome 136 it also refuses a debugging port on
your normal profile. The extension (`chrome-extension/`, Manifest V3) sends each window's tabs (title, address, position, last-used
time) to sdesk and carries out "switch to this tab". Everything goes over a WebSocket on `127.0.0.1:47631`, this computer
only, and sdesk refuses any connection that does not come from a browser extension (a web page cannot feed the taskbar).
The page icons come from your Chrome profile's own icon database, as for the single box.

Install it once: `chrome://extensions` > **Developer mode** > **Load unpacked** > the `chrome-extension` folder. It reconnects
by itself whenever sdesk restarts.

    ./run.sh --chrome-tabs off          # never
    ./run.sh --chrome-port 47777        # another port (change it in chrome-extension/background.js too)

Which X window is which Chrome window is found by title (an X window is named after its active tab) and then remembered.
Two windows that show the same title at the same moment can swap their groups until one of them changes tab.

## Clock and sound output

Left of the window icons the taskbar shows the time, a volume slider and the current sound output (for example *USB Headset*). The window
icons stay where they are: these two boxes hang off the left side of the row. Hover the clock for the date.

* click the sound box: switch to the next output, and whatever is playing moves along, so you hear the change at once;
* right-click it: pick any output from a list;
* the slider left of it is the volume (0-100%) of the current output: drag the knob or click on the track, or scroll the
  mouse wheel over the slider or the sound box (5% per notch); middle-click either one to mute or unmute (the slider greys
  out while muted). It follows volume changes made elsewhere, such as the keyboard's volume keys.

By default a click cycles through every real output. With `--sound-match TEXT` it cycles only through the outputs whose
name contains TEXT (for example `logitech` for two Logitech headsets), skipping the built-in audio and HDMI; if fewer than two
match it cycles through every real output again. It talks to the sound server with
`pactl` in a background thread, so the bar never waits for it, and it follows changes made elsewhere (the Deepin control
center, a headset being plugged in).

    ./run.sh --sound-match "usb"    # cycle only through the outputs containing "usb"
    ./run.sh --sound off            # no sound box

## Battery (mouse, Dygma Defy)

Between the clock and the volume slider: per device an icon and the percentage (mouse, Defy left, Defy right). At 20% or
less it is orange; while charging (or full on the cable) it is teal with a bolt; a device that cannot be read is dimmed
with a dash. The tooltip gives the exact values, what each device is doing, and the time of the last read.

`sdesk/battery.py` reads both on a worker thread, once a minute:

- **Dygma Defy**: the Focus protocol on `/dev/serial/by-id/usb-DYGMA_DEFY_*`: `wireless.battery.left.level`,
  `.right.level`, `.left.status`, `.right.status` (status 0 = on battery, 1 = charging, 2 = charged, 3 = fault, 4 = that
  half is not connected; from Bazecor's source). Every reply ends with a line `.`; old input is thrown away before each
  command, so a late reply can never shift the answers. The port is opened with a non-blocking `flock` (like Bazecor's
  serial library does) and closed at once; if Bazecor holds it, the last values stay and the tooltip says so.
- **Logitech mouse**: HID++ 2.0 on the receiver's vendor interface (`/dev/hidraw*`, vendor 046d, a receiver product id,
  report id 0x11 in its descriptor). The headset (046d:0aa7) is not a receiver. Feature UNIFIED_BATTERY (0x1004) first,
  then BATTERY_STATUS (0x1000), then BATTERY_VOLTAGE (0x1001). A sleeping mouse shows as not readable. The receiver needs
  the udev rule in `udev/` (see the README).

`--battery off` hides it and reads nothing. `lab/demo_battery.py` shows it in the lab with stand-in values.

## Toggl timer

<img src="media/toggl-bar-states.png" alt="Offline, running, forgotten (red), Second Brain down (orange ring)" width="560">

Right of the clock, plain like it. `sdesk/toggl.py` talks to Second Brain (`--toggl-url`, default
`http://127.0.0.1:8769`), which holds the Toggl token:

| Call | Used for |
| --- | --- |
| `GET /api/ws/toggl/current` | the running timer; read every 45 s and right after an own action (Second Brain caches it 30 s) |
| `GET /api/ws/toggl/projects` | the active projects for the search (every 15 min) |
| `GET /api/ws/toggl/entries?limit=200` | "start again", the previous entry and today's total (every 5 min) |
| `GET /openapi.json` | is `PATCH /current` there? Until it is, the description is read-only with the tooltip "needs Second Brain update" |
| `POST /api/ws/toggl/start` | Start, a "start again" row, "Back to …" (Second Brain stops a running timer first) |
| `POST /api/ws/toggl/stop` | Stop, middle-click, Super+Shift+T |
| `PATCH /api/ws/toggl/current` | Save a changed description |

All calls run on one worker thread; GTK only gets the result. The seconds are counted locally from the start time.
A failed read keeps the last known state and turns the ring orange; the tooltip and the card say why. Nothing is started,
stopped or changed by itself: only a click or a hotkey does that.

- **Idle**: "Start timer". The card has a search field (client and project name, every word must match), up to four
  recent entries to start again (one per project + description), the matching projects, then the chosen project, a
  description field and Start. Toggl needs both a project and a description. Keys: ↑↓, Enter, Tab, Esc.
- **Running**: description, project, time. The card shows the start time and the running time, the description (Enter
  saves, at most 400 characters), **Stop** (Ctrl+Enter), **Back to: …** (the newest entry that is not the running one) and
  **Save**.
- **Today's total** (extra 6): finished entries that started today (local time) plus the running timer's part of today.
  The ring fills towards `--toggl-target` hours (0 = no ring); the card footer and the tooltip give the numbers. An entry
  stopped in Toggl itself only counts after Second Brain's hourly sync.
- **Shake** (extra 4): in `--toggl-work-hours` without a timer, "Start timer" shakes and lights up, then again every
  `--toggl-nag-every` minutes. The format is days and/or times: `mon-fri 09:00-18:00`, `mon,wed 9-17`, `off`.
- **Forgot** (extra 11): past `threshold` hours (16, from `/current`, or its `too_long`), the item and the time turn red;
  the card says to stop it and fix the end time in Toggl.
- **Hotkeys** (extra 9): Super+T opens the card; Super+T while it is open goes back to the previous entry; Super+Shift+T
  stops. Checked free on 2026-11-23: kwin has `Meta+T` only for the Krohnkite script, which is off; Deepin and key-nav-app
  (Super tap only) do not use them. If another program holds one, sdesk says so on start and the click still works.
  `--toggl-keys off` grabs nothing.

<img src="media/toggl-forgot.png" alt="A timer running for 17 h" width="420"> <img src="media/toggl-nag.png" alt="Start timer shakes" width="250">

To test without the real API (it bills customers): `lab/demo_toggl.py` runs sdesk in the lab against
`tests/fake_toggl.py`, a stand-in on port 18769. Change its state with `curl -XPOST localhost:18769/__fake -d '…'`
(see the script). The unit tests use the same stand-in.

## Thread badges (Claude Code, T3 Code)

The taskbar boxes of Claude and T3 Code carry small coloured count badges after their name: **orange** = threads that wait
for you, **green** = done since you last looked, **blue** = working (a light runs slowly round its edge). A box without a thread in any of these states shows
none, and nothing shows while the program has no window. Hover for the thread names; clicking the box does what it always
does and also marks its done threads as seen.

Only states the programs keep themselves are read (`sdesk/threads.py`):

- **Claude Code**: `status` ("busy", "idle", "waiting") in `~/.claude/sessions/<pid>.json`, for live processes only.
  Sessions started by T3 Code and headless SDK sessions are left out.
- **T3 Code**: its database `~/.t3/userdata/statev2.sqlite` (read-only): a running run = working; with an open question for
  you = waiting.
- "Done" is not kept by the programs: sdesk makes it from the change busy/waiting -> idle while it runs. It is lost when sdesk
  restarts.

Read every 3 s. `--threads off` disables it.

## Margins

`--gap` is the space between windows, `--margin` the space at the strip ends, `--vmargin` (default 12) the space above and
below the windows. One catch: kwin keeps a mostly-off-screen window's frame at least one of *its own* titlebar heights
from the top edge and moves it there if it is closer. Far-away windows in the strip are off-screen, so a window placed
higher than that would sit lower while parked and visibly *jump* up when a taskbar click scrolls it in. So the top is the
tallest titlebar among the windows that are showing (e.g. Shotcut: 51px), or `--vmargin` if none is taller, and it is the
same for every window: all windows share one top and one bottom, i.e. one height. Minimise the window with the tall
titlebar and everything moves back up to `--vmargin`.

## Options

    ./run.sh --gap 32 --margin 32 --scroll-step 600 --bar top --bar-height 48
    ./run.sh --restore-dock       # only if a crash left the dock off or hidden
    .venv/bin/python -m sdesk     # same, leaving Deepin's dock alone (use with --bar top)

## How it works

`sdesk` runs next to Deepin's own window manager instead of replacing it, so decorations, alt-tab,
the session and everything else stay as they are. It reads/moves windows via standard EWMH
(`_NET_CLIENT_LIST`, `_NET_MOVERESIZE_WINDOW`, `_NET_WORKAREA`), grabs Super+wheel on the root
window, and reserves the taskbar's strip with `_NET_WM_STRUT_PARTIAL`.

- `sdesk/layout.py` – pure strip maths · `sdesk/controller.py` – model, drag/resize, animation, add-window slot
- `sdesk/xwm.py` – X11 backend (also the invisible input-only windows that catch right-clicks in the gaps)
- `sdesk/taskbar.py` – GTK taskbar + drop outline · `sdesk/menu.py` – add-window menu · `sdesk/app.py` – wiring · `sdesk/dock.py` – switch Deepin's dock off/on

### Work at rest

While nothing moves, sdesk does as little as it can (issue #2):

- The taskbar repaints only what changed: the "working" thread badges 20 times a second and the Toggl timer once a
  second, not the whole bar. Today's Toggl total is added up once for each update from Second Brain; only the running
  timer is counted again.
- `xwm.py` asks every window of `_NET_CLIENT_LIST` to report its changes (`StructureNotify`, `PropertyNotify`) and
  counts them (`geometry_serial`). The scans of the window list (the sidebar, the windows that lie over a gap) are read
  again only after such a change.
- The controller compares window sizes (`reconcile`) only after such a change or after it moved a window itself.
- No timer looks at the pointer or the windows 33 times a second any more (issue #30). The main loop waits for the X
  connection (`XEvents` in `app.py`) and for a slow timer of 1 second. The fast timer of 30 ms (`pace.py`) starts when
  an X event changed a window of the list, when sdesk moves windows itself, and when the menu or the Toggl card opens.
  It stops by itself when all of these are over: no mouse button is held, no drag or resize by hand is under way, the
  menu and the card are closed, and every check has seen the last change.
- A drag or a resize by hand needs no event of the mouse: kwin moves or resizes the window, the window reports that
  (`ConfigureNotify`), and that starts the fast timer. It then reads the pointer 33 times a second, as before, until the
  button is released.
- The safety net, for a change that came without an event: the slow timer reads the pointer once a second (one request),
  and every check of the windows runs once in 30 seconds all the same (`REST_S`). Before issue #30 that was every
  2 seconds; one such pass is about 9 requests for each window.

Not cached: what a drag or a resize by hand reads (the pointer 33 times a second, the frame of the window under way).

Measured in the lab (Xvfb, kwin_x11 without compositor, 6 windows and a sidebar, 10 s): the main thread woke 100 times a
second before issue #30 and 2 times after it (9 in the 10 seconds that hold the pass of every 30 seconds; 4 on average),
and used 1.0% and 0.2% of one core. With one "working" badge: 140 and 46 times a second; the badge itself repaints 20 times a second.

To measure: `lab/demo_cpu.py` runs sdesk in the lab with a running stand-in timer and one "working" badge (add
`--threads off` for no badge), then `top -b -d 20 -n 2 -p <pid>` for the CPU, and for the wake-ups of the main thread
read `voluntary_ctxt_switches` in `/proc/<pid>/task/<pid>/status` twice, 10 seconds apart. Each X request that waits for
an answer counts as one wake-up there.

## A desktop icon to start and stop it

    launcher/install.sh            # puts "Scrolling Desktop" on the desktop and in the application menu
    launcher/install.sh --remove

Click the icon: if sdesk is running it is stopped (windows and the Deepin dock come back as they were), otherwise it is
started; a notification says what happened. Right-click the icon (or its menu entry) for separate *Start* / *Stop*. The
same from a terminal: `./sdesk-toggle [toggle|start|stop|status]`. It only ever matches processes started as
`python -m sdesk`, and a stop that hangs is escalated to a kill, after which the guardian restores everything. sdesk does
not start by itself at login; to make it, add `Exec=/path/to/slopslide/sdesk-toggle start` as an
autostart entry.

## Development

    .venv/bin/python -m pytest              # layout + controller logic, no X needed
    .venv/bin/python lab/record_media.py    # re-record the videos and screenshots of the README (needs the lab, see below)
    lab/start_lab.sh                        # isolated Xvfb (free display from :99) + own kwin_x11 + own D-Bus; one LAB per thread
    COMPOSE=X lab/start_lab.sh              # same, with kwin's own compositor (transparency; Xvfb has no real OpenGL)
    . /tmp/sdesk-lab/env                    # the lab's DISPLAY and XDG_RUNTIME_DIR (never share the real ones)
    .venv/bin/python lab/demo_window.py Files nautilus 3b6ea5 &    # spawn test windows
    .venv/bin/python -m sdesk &
    .venv/bin/python lab/shot.py out.png                            # screenshot
    .venv/bin/python lab/demo_cpu.py --sound off --battery off &    # instead of -m sdesk: the "at rest" scenario, to measure CPU
    .venv/bin/python lab/check_pace.py . /tmp/pace.json             # wake-ups at rest, and drag / resize / menu / sidebar by xdotool (issue #30)
    lab/stop_lab.sh

The lab never sets `KWIN_COMPOSE`: Deepin saves that in a dconfig shared with the real session, which silently switched the real desktop to "performance" mode. It suspends the lab compositor over the lab's own D-Bus instead.

## Known limits (v1)

- Single monitor . Windows on other virtual desktops, fullscreen windows, dialogs and
  other transient windows are left alone and not shown in the taskbar. Windows that were already minimised when
  sdesk started do get a (dimmed) button.
- Windows are moved over X, so a fast scroll can show slight tearing without compositing.
- If kwin ever refuses the Super+wheel grab (another program owns it), sdesk says so and the taskbar
  still works.
- The lab cannot show Deepin's own effects (rounded corners, the outline, blur); those were checked on the real session.
