"""HbbTV Blocker enforcement daemon. Run as root next to the dashboard:

    sudo python3 intercept.py

The TV is connected to a Wi-Fi hotspot on this machine (interface set in
hash_and_dates.json). Two parts work together:

  * DNS monitor (background thread): sniffs the TV's DNS answers, guesses the
    channel being watched from the domains its HbbTV app contacts (CHANNEL_PATTERNS),
    and writes the domains found in EasyList or the Pi-hole list to
    tracking_domains_lists.json.
  * Enforcer (main thread): once per second, compares config.json (written by the
    dashboard) and the current channel with what is applied, and updates iptables:
      allow    no rule
      noTrack  drop packets mentioning a domain in blocklists/<Channel>.txt
      block    drop all traffic arriving on the hotspot interface
    plus, if http_setting is "block", drop all forwarded plain-HTTP traffic.
    It also refreshes easylist.txt and pihole.txt once a week.

Ctrl+C removes every iptables rule this program added.
"""

import asyncio
import json
import signal
import threading
from datetime import date

import pyshark
import requests
from adblockparser import AdblockRules

from firewall import (CONFIG_FILE, STATE_FILE, TOOL_DIR, RuleSet, drop_all_rule, drop_http_rule,
                      drop_string_rule, network_interface)

# (substring of a contacted domain, channel name in config.json and blocklists/)
CHANNEL_PATTERNS = [
    ("mediaset", "Mediaset"), ("rai", "Rai"), ("kbbtv", "ParamountNetwork"),
    ("sportitalia", "Sportitalia"), ("smartclip", "Sportitalia"), ("rds", "RDS"),
    ("castoola", "Discovery"), ("dplayservices", "Discovery"), ("rtl", "RTL"),
    ("kisscms", "RadioKissKiss"), ("timvision", "Cairo"), ("limone", "Cairo"),
]

EASYLIST_FILE = TOOL_DIR / "easylist.txt"
PIHOLE_FILE = TOOL_DIR / "pihole.txt"
EASYLIST_URL = "https://easylist.to/easylist/easylist.txt"
PIHOLE_URL = "https://raw.githubusercontent.com/StevenBlack/hosts/master/hosts"
LIST_MAX_AGE_DAYS = 6
BLOCKLIST_DIR = TOOL_DIR / "blocklists"
TRACKING_DOMAINS_FILE = TOOL_DIR / "tracking_domains_lists.json"
POLL_SECONDS = 1


def guess_channel(domain):
    for pattern, channel in CHANNEL_PATTERNS:
        if pattern in domain:
            return channel
    return None


class TrackerLists:
    """EasyList and Pi-hole lists, refreshed when older than LIST_MAX_AGE_DAYS."""

    def __init__(self):
        self.lock = threading.Lock()
        self.refresh_if_old()
        self.load()

    def load(self):
        easylist = EASYLIST_FILE.read_text(errors="replace").splitlines()
        rules = AdblockRules([line.strip() for line in easylist])  # slow: build once, not per domain
        pihole = PIHOLE_FILE.read_text(errors="replace")
        with self.lock:
            self.easylist, self.pihole = rules, pihole

    def refresh_if_old(self):
        """Download fresh lists if the last download is too old. Returns True if it downloaded."""
        state = json.loads(STATE_FILE.read_text())
        age = (date.today() - date.fromisoformat(state["download_date"])).days
        if age < LIST_MAX_AGE_DAYS:
            return False
        print(f"Blocklists are {age} days old: downloading new ones")
        try:
            for url, path in [(EASYLIST_URL, EASYLIST_FILE), (PIHOLE_URL, PIHOLE_FILE)]:
                response = requests.get(url, timeout=60)
                response.raise_for_status()
                path.write_bytes(response.content)
        except requests.RequestException as error:
            print("Download failed, keeping the old lists:", error)
            return False
        state["download_date"] = str(date.today())
        STATE_FILE.write_text(json.dumps(state, indent=4))
        return True

    def is_tracker(self, domain):
        with self.lock:
            return domain in self.pihole or self.easylist.should_block(domain)


class DnsMonitor:
    """Follows the TV's DNS answers to know which channel is on and which trackers it contacts."""

    def __init__(self, interface, lists):
        self.interface = interface
        self.lists = lists
        self.channel = None
        self.checked = set()
        self.trackers = set()

    def run(self):
        asyncio.set_event_loop(asyncio.new_event_loop())  # pyshark needs an event loop in this thread
        capture = pyshark.LiveCapture(interface=self.interface,
                                      display_filter="dns.flags.response == 1 && dns.qry.type == 1")
        for packet in capture.sniff_continuously():
            domain = str(packet.dns.qry_name)
            print("Contacted host:", domain)

            channel = guess_channel(domain)
            if channel and channel != self.channel:
                print("Channel detected:", channel)
                self.channel = channel

            if domain not in self.checked:
                self.checked.add(domain)
                if self.lists.is_tracker(domain):
                    self.trackers.add(domain)
                    TRACKING_DOMAINS_FILE.write_text(json.dumps(sorted(self.trackers)))


class Enforcer:
    """Keeps iptables in line with config.json and the channel being watched."""

    def __init__(self, interface):
        self.interface = interface
        self.channel_rules = RuleSet()
        self.http_rules = RuleSet()
        self.config = None
        self.applied_channel_mode = None
        self.http_blocked = False

    def read_config(self):
        try:
            self.config = json.loads(CONFIG_FILE.read_text())
        except json.JSONDecodeError:
            pass  # the dashboard is writing the file: keep the previous configuration

    def apply_http(self):
        blocked = self.config["http_setting"] != "allow"
        if blocked != self.http_blocked:
            print("HTTP traffic", "blocked" if blocked else "allowed")
            if blocked:
                self.http_rules.insert_first(drop_http_rule(self.interface))
            else:
                self.http_rules.clear()
            self.http_blocked = blocked

    def apply_channel(self, channel):
        mode = self.config["channel_list"].get(channel, "allow") if channel else None
        if (channel, mode) == self.applied_channel_mode:
            return
        self.channel_rules.clear()
        if mode == "noTrack":
            print(f"{channel}: blocking tracking domains")
            blocklist = (BLOCKLIST_DIR / f"{channel}.txt").read_text().split()
            for domain in blocklist:
                self.channel_rules.append(drop_string_rule("INPUT", domain, self.interface))
                self.channel_rules.append(drop_string_rule("OUTPUT", domain))
        elif mode == "block":
            print(f"{channel}: blocking all traffic")
            self.channel_rules.append(drop_all_rule("INPUT", self.interface))
        elif channel:
            print(f"{channel}: allowing all traffic")
        self.applied_channel_mode = (channel, mode)

    def remove_all_rules(self):
        self.channel_rules.clear()
        self.http_rules.clear()


def main():
    interface = network_interface()
    lists = TrackerLists()
    monitor = DnsMonitor(interface, lists)
    enforcer = Enforcer(interface)

    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    signal.signal(signal.SIGTERM, lambda *_: stop.set())

    threading.Thread(target=monitor.run, daemon=True).start()
    print(f"Listening on {interface}. Press Ctrl+C to stop and remove all rules.")
    try:
        while not stop.is_set():
            if lists.refresh_if_old():
                lists.load()
            enforcer.read_config()
            enforcer.apply_http()
            enforcer.apply_channel(monitor.channel)
            stop.wait(POLL_SECONDS)
    finally:
        print("Removing all iptables rules added by HbbTV Blocker")
        enforcer.remove_all_rules()


if __name__ == "__main__":
    main()
