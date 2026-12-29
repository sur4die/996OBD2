#!/usr/bin/env python3
"""
Persistent serial host for an ELM327-style adapter.

Start this ONCE. It opens the COM port and keeps it open. Edit kwp.py as much as
you like, then type `reload` and `run ...` at the prompt -- the serial port is
never closed, so you never need to press the button on the adapter.

  pip install pyserial
  python serial_handler.py --port COM4

Console commands:
  run <args>     run kwp.py with the given args (e.g. run sweep --header "81 10 F1")
  reload         re-import kwp.py after you edit it (port stays open)
  raw <ATcmd>    send an AT command to the adapter (AT commands only)
  trace on|off   show every command/reply (use this when something hangs)
  status         show port state
  open           reopen the port (after a drop / button press)
  quit           close the port and exit  (this is the only thing that closes it)

Ctrl+C during a run stops that run only; the port stays open.
"""
import argparse
import cmd
import importlib
import shlex
import sys
import time
import traceback

try:
    import serial
    from serial.tools import list_ports
except ImportError:
    sys.exit("pyserial is required:  pip install pyserial")


class SerialLink:
    """Owns the serial port and the ELM prompt framing. Knows nothing about KWP."""

    def __init__(self, port, baud=115200, timeout=3.0):
        self.port = port
        self.baud = baud
        self.timeout = timeout
        self.ser = None
        self.trace = False        # print every TX/RX line
        self.last_prompt = True   # did the last command end with the ELM '>' prompt?

    @property
    def is_open(self):
        return self.ser is not None and self.ser.is_open

    def open(self):
        if self.is_open:
            return
        self.ser = serial.Serial(self.port, self.baud, timeout=0.1, write_timeout=2)

    def close(self):
        if self.ser is not None:
            self.ser.close()
            self.ser = None

    def _read(self, timeout):
        """Read until the '>' prompt or timeout. Returns (text, got_prompt)."""
        buf = b""
        got_prompt = False
        end = time.time() + timeout
        while time.time() < end:
            chunk = self.ser.read(256)
            if chunk:
                buf += chunk
                if b">" in buf:
                    got_prompt = True
                    break
        return buf.decode("ascii", errors="ignore"), got_prompt

    def cmd(self, text, timeout=None):
        """Send one command, return the reply as a list of non-empty lines."""
        self.ser.reset_input_buffer()
        if self.trace:
            print("  >>", text, flush=True)
        self.ser.write((text + "\r").encode("ascii"))
        raw, self.last_prompt = self._read(timeout or self.timeout)
        lines = []
        for ln in raw.replace("\r", "\n").split("\n"):
            ln = ln.replace(">", "").strip()
            if ln and ln.upper() != text.upper():
                lines.append(ln)
        if self.trace:
            print("  <<", lines, "" if self.last_prompt else "(NO PROMPT - timed out)", flush=True)
        return lines

    def resync(self):
        """Abort whatever the adapter is doing and get back to a clean prompt."""
        if not self.is_open:
            return
        self.ser.write(b"\r")
        self._read(2.0)
        self.ser.reset_input_buffer()


class Console(cmd.Cmd):
    intro = "Serial port open. Commands: run, reload, raw, trace, status, open, quit. Type help <cmd> for details."
    prompt = "kwp> "

    def __init__(self, link):
        super().__init__()
        self.link = link
        self.kwp = importlib.import_module("kwp")

    def emptyline(self):
        pass

    def do_run(self, arg):
        """run <args>   Run kwp.py (e.g. run sweep --start 0 --end 0x40). `run -h` for options."""
        if not self.link.is_open:
            print("Port is closed. Press the adapter button if needed, then type `open`.")
            return
        argv = [t.strip("\"'") for t in shlex.split(arg, posix=False)]
        try:
            self.kwp.run(self.link, argv)
        except KeyboardInterrupt:
            print("\nInterrupted. Port left open.")
            self._safe_resync()
        except SystemExit:
            pass  # argparse -h / usage errors
        except serial.SerialException as e:
            print("Serial error:", e)
            print("If the adapter stopped responding, press its button and type `open`.")
        except Exception:
            traceback.print_exc()
            self._safe_resync()

    def do_reload(self, arg):
        """reload   Re-import kwp.py after editing. The serial port is untouched."""
        try:
            self.kwp = importlib.reload(self.kwp)
            print("kwp.py reloaded.")
        except Exception:
            traceback.print_exc()
            print("Reload failed; still using the previously loaded version.")

    def do_raw(self, arg):
        """raw <ATcmd>   Send an AT command to the adapter (e.g. raw ATDP). AT commands only."""
        text = arg.strip()
        if not text.upper().startswith("AT"):
            print("raw only accepts AT commands. Use `run` for KWP requests.")
            return
        try:
            for ln in self.link.cmd(text):
                print(ln)
        except Exception as e:
            print("Error:", e)

    def do_trace(self, arg):
        """trace on|off   Print every command sent to and line received from the adapter."""
        self.link.trace = arg.strip().lower() != "off"
        print("trace", "on" if self.link.trace else "off")

    def do_status(self, arg):
        """status   Show port state."""
        print("port=%s baud=%d open=%s" % (self.link.port, self.link.baud, self.link.is_open))

    def do_open(self, arg):
        """open   (Re)open the serial port."""
        try:
            self.link.open()
            print("Port open.")
        except Exception as e:
            print("Could not open port:", e)

    def do_quit(self, arg):
        """quit   Close the port and exit."""
        self.link.close()
        return True

    do_exit = do_quit
    do_EOF = do_quit

    def _safe_resync(self):
        try:
            self.link.resync()
        except Exception:
            pass


def main():
    ap = argparse.ArgumentParser(description="Persistent serial host for ELM327-style adapters")
    ap.add_argument("--port", required=True, help="e.g. COM4")
    ap.add_argument("--baud", type=int, default=115200, help="try 115200, 38400, 500000")
    ap.add_argument("--timeout", type=float, default=3.0)
    ap.add_argument("--trace", action="store_true", help="show every TX/RX line")
    args = ap.parse_args()

    link = SerialLink(args.port, args.baud, args.timeout)
    link.trace = args.trace
    try:
        link.open()
    except serial.SerialException as e:
        available_ports = list(list_ports.comports())
        if available_ports:
            ports = ", ".join("%s (%s)" % (port.device, port.description) for port in available_ports)
            detail = "Detected serial ports: " + ports
        else:
            detail = "No serial ports were detected. Connect the adapter and check its driver and Device Manager."
        sys.exit("Could not open %s: %s\n%s" % (args.port, e, detail))
    link.resync()  # clear any leftover state from a previous session
    try:
        Console(link).cmdloop()
    except KeyboardInterrupt:
        print()
    finally:
        link.close()


if __name__ == "__main__":
    main()