"""One global setting for optional Next steps cards. Only change on owner request."""
import os
from pathlib import Path
import sys
import tempfile

STATE = Path(__file__).resolve().with_name("state")


def status():
    """A missing state file means ON, the default for a fresh or updated installation."""
    try:
        value = STATE.read_bytes()
    except FileNotFoundError:
        return "ON"
    except OSError:
        return "UNKNOWN"
    return {b"ON\n": "ON", b"OFF\n": "OFF"}.get(value, "UNKNOWN")


if __name__ == "__main__":
    if sys.argv[1:] not in (["status"], ["on"], ["off"]):
        raise SystemExit("Usage: switch.py status|on|off")
    action = sys.argv[1]
    if action != "status":
        with tempfile.NamedTemporaryFile(dir=STATE.parent, delete=False) as out:
            out.write((action.upper() + "\n").encode("ascii"))
            out.flush()
            os.fsync(out.fileno())
        os.replace(out.name, STATE)
    actual = status()
    print(actual)
    if actual == "UNKNOWN" or (action != "status" and actual != action.upper()):
        raise SystemExit(1)
