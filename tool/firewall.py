"""iptables helpers shared by the dashboard (configDashboard/views.py) and intercept.py.

Commands are run without a shell, so domains typed in the dashboard cannot inject commands.
"""

import json
import subprocess
from pathlib import Path

TOOL_DIR = Path(__file__).resolve().parent
CONFIG_FILE = TOOL_DIR / "config.json"        # written by the dashboard, read by intercept.py
STATE_FILE = TOOL_DIR / "hash_and_dates.json"  # network interface + last blocklist download date


def network_interface():
    """Interface of the Wi-Fi hotspot the TV is connected to (set in hash_and_dates.json)."""
    return json.loads(STATE_FILE.read_text())["network_interface"]


def iptables(action, rule):
    """Run `iptables <action> <rule...>`, e.g. iptables("-A", ["INPUT", "-j", "DROP"])."""
    subprocess.run(["iptables", action, *rule], check=False)


def drop_string_rule(chain, domain, interface=None):
    """Rule dropping every packet whose payload contains `domain` (e.g. in the HTTP Host or TLS SNI)."""
    rule = [chain] + (["-i", interface] if interface else [])
    return rule + ["-m", "string", "--string", domain, "--algo", "bm", "--to", "65535", "-j", "DROP"]


def drop_all_rule(chain, interface):
    return [chain, "-i", interface, "-j", "DROP"]


def drop_http_rule(interface):
    """Rule dropping plain-HTTP (port 80) traffic forwarded from the TV."""
    return ["FORWARD", "-i", interface, "-p", "tcp", "--destination-port", "80", "-j", "DROP"]


class RuleSet:
    """iptables rules added by this process, so that they can all be removed again."""

    def __init__(self):
        self.rules = []

    def append(self, rule):
        iptables("-A", rule)
        self.rules.append(rule)

    def insert_first(self, rule):
        iptables("-I", [rule[0], "1", *rule[1:]])
        self.rules.append(rule)

    def remove(self, rule):
        if rule in self.rules:
            iptables("-D", rule)
            self.rules.remove(rule)

    def clear(self):
        for rule in reversed(self.rules):
            iptables("-D", rule)
        self.rules.clear()
