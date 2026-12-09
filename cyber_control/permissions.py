"""udev rule installation through pkexec."""

import os
import shutil
import subprocess
import tempfile

RULE_PATH = "/etc/udev/rules.d/71-cyber-control.rules"
RULE_SAFE = (
    "# Cyber Control: let the logged-in user configure INPHIC mice (vendor 32c2).\n"
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="32c2", TAG+="uaccess", MODE="0660"\n'
)
RULE_OPEN = (
    "# Cyber Control: any local user may configure INPHIC mice (vendor 32c2).\n"
    'SUBSYSTEM=="hidraw", ATTRS{idVendor}=="32c2", TAG+="uaccess", MODE="0666"\n'
)
RELOAD = "udevadm control --reload-rules && udevadm trigger --subsystem-match=hidraw --action=add"


def manual_command(open_to_all: bool = False) -> str:
    rule = RULE_OPEN if open_to_all else RULE_SAFE
    line = rule.splitlines()[1]
    return f"echo '{line}' | sudo tee {RULE_PATH} && sudo {RELOAD}"


def install_rule(open_to_all: bool = False) -> tuple[bool, str]:
    """Install the rule as root. Returns (ok, detail)."""
    if shutil.which("pkexec") is None:
        return False, "pkexec"
    rule = RULE_OPEN if open_to_all else RULE_SAFE
    fd, tmp = tempfile.mkstemp(prefix="cyber-control-", suffix=".rules")
    try:
        with os.fdopen(fd, "w") as handle:
            handle.write(rule)
        script = f"install -m 644 '{tmp}' '{RULE_PATH}' && {RELOAD}"
        result = subprocess.run(["pkexec", "sh", "-c", script], capture_output=True, text=True, timeout=180)
    except (OSError, subprocess.TimeoutExpired) as error:
        return False, str(error)
    finally:
        try:
            os.unlink(tmp)
        except OSError:
            pass
    if result.returncode == 126 or result.returncode == 127:
        return False, "cancelled"
    if result.returncode != 0:
        return False, (result.stderr or result.stdout).strip()[:300]
    return True, ""
