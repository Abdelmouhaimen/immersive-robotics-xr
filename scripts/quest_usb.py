"""Quest 3 over USB (developer mode): record the device, link it to the host, watch the live-bench session.

OS-neutral (needs `adb` on PATH; Linux, macOS or Windows). The Wi-Fi route (`irsp serve --lan`) needs none of this.

    uv run python scripts/quest_usb.py info              # headset model, OS and Quest Browser versions (session sheet §0)
    uv run python scripts/quest_usb.py connect           # adb reverse + open http://localhost:8765/?ws=live in Quest Browser
    uv run python scripts/quest_usb.py watch             # print the live session's link stats and pushes every 5 s;
                                                         # re-adds the USB forward after a headset reboot or replug
    uv run python scripts/quest_usb.py devtools          # forward Quest Browser's DevTools socket to 127.0.0.1:9223

Over USB the page is http://localhost, a secure context, so WebXR works without a certificate or pairing code.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
import urllib.request

BROWSER = "com.oculus.browser"


def adb(*args: str, check: bool = True) -> str:
    if shutil.which("adb") is None:
        sys.exit("adb not found on PATH (Android platform-tools).")
    r = subprocess.run(["adb", *args], capture_output=True, text=True)
    if check and r.returncode != 0:
        sys.exit(f"adb {' '.join(args)} failed: {(r.stderr or r.stdout).strip()}")
    return r.stdout.strip()


def device_ok() -> None:
    lines = [ln for ln in adb("devices", "-l").splitlines()[1:] if ln.strip()]
    if not lines:
        sys.exit("No headset seen by adb. Plug in the cable, put the headset on and accept 'Allow USB debugging'.")
    line = lines[0]
    if "no permissions" in line:
        sys.exit("adb sees the headset but has no USB permission (Linux udev rule missing). See tests/device/QUEST_SESSION_SHEET.md §1b.")
    if "unauthorized" in line:
        sys.exit("Headset not authorised yet: put it on and accept 'Allow USB debugging' (tick 'Always allow').")


def prop(name: str) -> str:
    return adb("shell", "getprop", name, check=False)


def cmd_info(_: argparse.Namespace) -> None:
    device_ok()
    pkg = adb("shell", "dumpsys", "package", BROWSER, check=False)
    bver = next((ln.split("=", 1)[1] for ln in pkg.splitlines() if "versionName=" in ln), None)
    batt = adb("shell", "dumpsys", "battery", check=False)
    level = next((ln.split(":", 1)[1].strip() for ln in batt.splitlines() if ln.strip().startswith("level:")), None)
    print(json.dumps({
        "model": prop("ro.product.model"), "manufacturer": prop("ro.product.manufacturer"),
        "os_build": prop("ro.build.display.id"), "os_incremental": prop("ro.build.version.incremental"),
        "android_release": prop("ro.build.version.release"), "quest_browser_version": bver, "battery_percent": level,
    }, indent=2))


def cmd_connect(a: argparse.Namespace) -> None:
    device_ok()
    adb("reverse", f"tcp:{a.port}", f"tcp:{a.port}")
    url = f"http://localhost:{a.port}/?ws=live"
    adb("shell", "am", "start", "-a", "android.intent.action.VIEW", "-d", url, BROWSER)
    print(f"Quest localhost:{a.port} -> host 127.0.0.1:{a.port}. Opened {url} in Quest Browser.")
    print("In the headset: Live bench -> Enter VR. Keep `irsp serve` running on this PC.")


def keep_usb_forward(port: int, state: dict) -> None:
    """A headset reboot or a cable replug clears `adb reverse`: the page then cannot reach this PC (touch, speech and
    state all stop). Re-add it whenever the headset is present and the forward is missing; say so once per change."""
    if shutil.which("adb") is None:
        return
    try:
        dev = subprocess.run(["adb", "devices"], capture_output=True, text=True, timeout=5).stdout
        present = any(ln.strip().endswith("\tdevice") for ln in dev.splitlines()[1:])
        if not present:
            if state.get("usb") != "absent":
                print(f"{time.strftime('%H:%M:%S')} headset not on USB (asleep, rebooting or unplugged)", flush=True)
            state["usb"] = "absent"
            return
        fw = subprocess.run(["adb", "reverse", "--list"], capture_output=True, text=True, timeout=5).stdout
        if f"tcp:{port}" not in fw:
            subprocess.run(["adb", "reverse", f"tcp:{port}", f"tcp:{port}"], capture_output=True, text=True, timeout=5)
            print(f"{time.strftime('%H:%M:%S')} USB forward was missing (headset rebooted or replugged): re-added "
                  f"localhost:{port}; reload the page in the headset", flush=True)
        state["usb"] = "ok"
    except subprocess.TimeoutExpired:
        print(f"{time.strftime('%H:%M:%S')} adb did not answer within 5 s", flush=True)


def cmd_watch(a: argparse.Namespace) -> None:
    url = f"http://127.0.0.1:{a.port}/api/sandbox/live"
    usb: dict = {}
    while True:
        if not a.no_usb:
            keep_usb_forward(a.port, usb)
        try:
            data = json.load(urllib.request.urlopen(url, timeout=3))
        except Exception as e:                                   # host restarting or not running
            print(f"{time.strftime('%H:%M:%S')} host not reachable: {e}", flush=True)
            time.sleep(a.every)
            continue
        for s in data["sessions"]:
            ls = s.get("link_stats") or {}
            xr = s["xr_input"]
            hand = ls.get("hand_update_rate_hz") or {}
            print(f"{time.strftime('%H:%M:%S')} {s['session_id'][:8]} t={s['sim_time_s']}s {xr['source_device'] or 'no XR'} "
                  f"samples={xr['received']} rejected={xr['rejected']} schema_failed={xr['schema_failed']} | "
                  f"ack median/p95={ls.get('input_to_ack_ms_median')}/{ls.get('input_to_ack_ms_p95')} ms "
                  f"clock±{ls.get('clock_uncertainty_ms')} | xr {ls.get('xr_frame_rate_hz')} Hz in {ls.get('input_rate_hz')} Hz "
                  f"state {ls.get('snapshot_rate_hz')} Hz hands L/R {hand.get('left')}/{hand.get('right')} | "
                  f"pushes={len(s['pushes'])} events={s['interaction_event_counts']} overruns={s['overruns']} | "
                  f"out_of_order={xr.get('out_of_order')} paused={s.get('paused')} last_error={xr.get('last_error')} | "
                  f"{s.get('input_label', '')[-40:]} | {ls.get('xr_kind')} step={ls.get('mr_state')} last_pad={ls.get('last_pad')}", flush=True)
        if not data["sessions"]:
            print(f"{time.strftime('%H:%M:%S')} no live-bench session open", flush=True)
        if a.once:
            return
        time.sleep(a.every)


def cmd_devtools(a: argparse.Namespace) -> None:
    device_ok()
    socks = adb("shell", "cat", "/proc/net/unix", check=False)
    names = sorted({ln.split()[-1].lstrip("@") for ln in socks.splitlines() if "devtools_remote" in ln})
    if not names:
        sys.exit("No DevTools socket: open Quest Browser first.")
    adb("forward", f"tcp:{a.local}", f"localabstract:{names[0]}")
    print(f"Quest Browser DevTools ({names[0]}) on http://127.0.0.1:{a.local}/json")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("info").set_defaults(fn=cmd_info)
    c = sub.add_parser("connect")
    c.add_argument("--port", type=int, default=8765)
    c.set_defaults(fn=cmd_connect)
    w = sub.add_parser("watch")
    w.add_argument("--port", type=int, default=8765)
    w.add_argument("--every", type=float, default=5.0)
    w.add_argument("--once", action="store_true")
    w.add_argument("--no-usb", action="store_true", help="do not re-add the adb reverse forward when it is missing")
    w.set_defaults(fn=cmd_watch)
    d = sub.add_parser("devtools")
    d.add_argument("--local", type=int, default=9223)
    d.set_defaults(fn=cmd_devtools)
    a = p.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
