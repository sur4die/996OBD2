"""
KWP2000 processor (read-only). Hot-reloadable: edit this file, type `reload` in the
serial_handler console, then `run ...`. It never opens or closes the serial port;
it only talks through the `link` object it is handed (link.cmd(text) -> list of lines).

Sends ONLY service 0x21 (ReadDataByLocalIdentifier) and 0x1A (ReadECUIdentification).
No write, IO-control, security-access, or flashing services.

Usage at the serial_handler prompt (ignition ON, engine OFF, battery maintainer connected):
  run sweep                          sweep LIDs 0x00-0xFF
  run sweep --header "81 10 F1"      target a specific module address
  run sweep --start 0x00 --end 0x40 -v
  run ident                          ECU identification (0x1A)
  run watch --lid 0x01               poll one LID, changed bytes in [brackets]
  run init                           just (re)initialise adapter + fast init
"""
import argparse
import csv
import re
import time
from datetime import datetime

ERR_WORDS = ("ERROR", "UNABLE", "BUSINIT", "STOPPED", "CANERROR", "FBERROR", "DATAERROR")
IDENT_OPTIONS = [0x80, 0x86, 0x87, 0x88, 0x89, 0x8A, 0x8B, 0x90, 0x91, 0x92,
                 0x94, 0x97, 0x9A, 0x9B, 0x9C, 0x9D, 0x9E, 0x9F]


# ---------------------------------------------------------------- adapter / session
HINT = """
  The adapter did not answer. Common causes:
   - wrong baud rate (restart serial_handler with --baud 38400 or 500000)
   - wrong COM port (Bluetooth often creates two; use the OUTGOING one)
   - another program still has the port, or the adapter needs its button pressed
  Use `trace on` to see raw traffic, and `raw ATI` to test the adapter alone."""


def _step(link, text, timeout=None):
    """Run one setup command, printing progress. Returns False if no prompt came back."""
    print("  %-9s" % text, end="", flush=True)
    out = link.cmd(text, timeout=timeout)
    print(" ->", out if link.last_prompt else "NO RESPONSE %s" % out, flush=True)
    return link.last_prompt


def fast_init(link):
    print("  ATFI      (fast init, up to 6s) ...", end="", flush=True)
    out = link.cmd("ATFI", timeout=6)
    if not link.last_prompt:
        print(" NO RESPONSE", flush=True)
        return False, out + ["(no prompt from adapter)"]
    flat = "".join(out).upper().replace(" ", "")
    ok = "OK" in flat and not any(w in flat for w in ERR_WORDS if w != "BUSINIT")
    print(" ->", out, flush=True)
    return ok, out


def init_adapter(link, header=None):
    if not _step(link, "ATZ", 3):
        print(HINT)
        return False, ["no response to ATZ"]
    time.sleep(0.5)
    for c in ("ATE0", "ATL0", "ATS0", "ATH1", "ATSP5", "ATKW0", "ATST FF"):
        if not _step(link, c):
            print(HINT)
            return False, ["no response to " + c]
    if header and not _step(link, "ATSH " + header):
        return False, ["no response to ATSH"]
    return fast_init(link)


# ---------------------------------------------------------------- request / parse
def parse(lines, sid, ident):
    """Return (kind, data). kind: pos / neg / nodata / error."""
    flat = "".join(lines).upper().replace(" ", "")
    if "NODATA" in flat:
        return "nodata", None
    for ln in lines:
        u = ln.upper()
        if "?" in u or any(w in u.replace(" ", "") for w in ERR_WORDS):
            return "error", ln
    pos_sid = (sid + 0x40) & 0xFF
    for ln in lines:
        if not re.fullmatch(r"[0-9A-Fa-f ]+", ln):
            continue
        toks = [int(t, 16) for t in re.findall(r"[0-9A-Fa-f]{2}", ln)]
        for i in range(1, len(toks) - 1):  # skip index 0 (format byte)
            if toks[i] == 0x7F and toks[i + 1] == sid:
                return "neg", toks[i + 2] if i + 2 < len(toks) else None
            if toks[i] == pos_sid and toks[i + 1] == ident:
                return "pos", toks[i + 2:-1]  # drop trailing checksum
    return "error", " | ".join(lines)


def request(link, sid, ident):
    """One request, with 'response pending' (0x78) handling and one re-init on error."""
    can_reinit = True
    lines = []
    for _ in range(4):
        lines = link.cmd("%02X %02X" % (sid, ident))
        kind, data = parse(lines, sid, ident)
        if kind == "neg" and data == 0x78:
            time.sleep(0.5)
            continue
        if kind == "error" and can_reinit:
            can_reinit = False
            ok, _ = fast_init(link)
            if not ok:
                return "error", data, lines
            continue
        return kind, data, lines
    return "error", "retries exhausted", lines


# ---------------------------------------------------------------- modes
def sweep(link, args, sid, ids, label):
    path = args.out or "%s_%s.csv" % (label, datetime.now().strftime("%Y%m%d_%H%M%S"))
    consecutive_err = 0
    found = 0
    with open(path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["id", "status", "detail", "payload_hex", "raw"])
        for ident in ids:
            kind, data, lines = request(link, sid, ident)
            raw = " | ".join(lines)
            if kind == "pos":
                found += 1
                consecutive_err = 0
                hx = " ".join("%02X" % b for b in data)
                print("%02X  POS  (%d bytes)  %s" % (ident, len(data), hx))
                w.writerow(["%02X" % ident, "pos", len(data), hx, raw])
            elif kind == "neg":
                consecutive_err = 0
                code = "%02X" % data if data is not None else "??"
                w.writerow(["%02X" % ident, "neg", code, "", raw])
                if args.verbose:
                    print("%02X  neg  code %s" % (ident, code))
            elif kind == "nodata":
                w.writerow(["%02X" % ident, "nodata", "", "", raw])
                if args.verbose:
                    print("%02X  no data" % ident)
            else:
                consecutive_err += 1
                w.writerow(["%02X" % ident, "error", data, "", raw])
                print("%02X  ERROR  %s" % (ident, data))
                if consecutive_err >= args.max_errors:
                    print("Too many consecutive errors; stopping. Check ignition/cable.")
                    break
            fh.flush()
            time.sleep(args.delay)
    print("\nDone. %d positive responses. Log: %s" % (found, path))


def watch(link, args):
    lid = args.lid
    prev = None
    print("Polling LID %02X every %.2fs (Ctrl+C to stop). Changed bytes in [brackets]." % (lid, args.interval))
    try:
        while True:
            kind, data, _ = request(link, 0x21, lid)
            stamp = datetime.now().strftime("%H:%M:%S")
            if kind == "pos":
                parts = []
                for i, b in enumerate(data):
                    changed = prev is not None and i < len(prev) and prev[i] != b
                    parts.append("[%02X]" % b if changed else " %02X " % b)
                print(stamp, "".join(parts))
                prev = data
            else:
                print(stamp, kind, data)
            time.sleep(args.interval)
    except KeyboardInterrupt:
        print("\nStopped watching.")


# ---------------------------------------------------------------- entry point
def parse_lid(value):
    try:
        lid = int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("LID must be an integer, e.g. 0x01") from exc
    if not 0 <= lid <= 0xFF:
        raise argparse.ArgumentTypeError("LID must be in range 0x00..0xFF")
    return lid


def build_parser():
    ap = argparse.ArgumentParser(prog="run", description="Read-only KWP2000 LID tools")
    ap.add_argument("mode", choices=["sweep", "ident", "watch", "init"])
    ap.add_argument("--header", help='ATSH header bytes, e.g. "81 10 F1" (omit for ELM default)')
    ap.add_argument("--start", type=parse_lid, default=0x00)
    ap.add_argument("--end", type=parse_lid, default=0xFF)
    ap.add_argument("--lid", type=parse_lid, help="LID for watch mode")
    ap.add_argument("--delay", type=float, default=0.05, help="pause between requests (s)")
    ap.add_argument("--interval", type=float, default=0.5, help="watch poll interval (s)")
    ap.add_argument("--max-errors", type=int, default=8)
    ap.add_argument("--out", help="CSV output path")
    ap.add_argument("--no-init", action="store_true",
                    help="skip adapter setup/fast init (use if the session is still alive)")
    ap.add_argument("-v", "--verbose", action="store_true", help="also print negative/no-data results")
    return ap


def run(link, argv):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.mode == "sweep" and args.start > args.end:
        parser.error("--start must be less than or equal to --end")

    if not args.no_init or args.mode == "init":
        print("Initialising adapter...")
        _step(link, "ATI", 2)
        ok, out = init_adapter(link, args.header)
        if not ok:
            print("Init FAILED. If the adapter answered but fast init failed: check ignition is ON,"
                  " the header, and that ATSP5 is the right protocol.")
            return
        print("Init OK.")
        if args.mode == "init":
            return

    if args.mode == "watch":
        if args.lid is None:
            print("watch needs --lid, e.g.  run watch --lid 0x01")
            return
        watch(link, args)
    elif args.mode == "ident":
        sweep(link, args, 0x1A, IDENT_OPTIONS, "ident")
    else:
        sweep(link, args, 0x21, range(args.start, args.end + 1), "lid_sweep")