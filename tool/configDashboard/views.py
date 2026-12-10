"""Dashboard pages and the small JSON API they use to change config.json.

config.json is read by intercept.py, which applies the channel modes and HTTP
setting with iptables. Custom domains from the blocklist page are blocked here directly.
"""

import json
import os
import re
import tempfile

from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.http import require_POST

from firewall import CONFIG_FILE, TOOL_DIR, drop_string_rule, iptables, network_interface

# (key in config.json and blocklists/, display name, TV channels it covers)
CHANNELS = [
    ("Rai", "Rai", "Rai 1, Rai Premium"),
    ("Mediaset", "Mediaset", "Canale 5, TGCOM24"),
    ("RadioKissKiss", "Radio Kiss Kiss", ""),
    ("Sportitalia", "SportItalia", ""),
    ("RDS", "RDS", ""),
    ("RTL", "RTL", ""),
    ("Discovery", "Discovery", "Real Time, Motor Trend"),
    ("ParamountNetwork", "Paramount Network", "Spike, Paramount"),
    ("Cairo", "Cairo Communication", "La7"),
]
MODES = {"allow": "Allow all", "noTrack": "No tracking", "block": "Block all"}
SECURE_MODE = "noTrack"

# A host name, bare word (matched anywhere in packets, like the shipped blocklists) or IPv4 address.
DOMAIN_RE = re.compile(r"^(?=.{1,253}$)([a-z0-9_-]{1,63}\.)*[a-z0-9_-]{1,63}$")


def load_config():
    config = json.loads(CONFIG_FILE.read_text())
    config.setdefault("custom_domains", [])
    return config


def save_config(config):
    """Write atomically, so intercept.py never reads a half-written file."""
    fd, tmp = tempfile.mkstemp(dir=CONFIG_FILE.parent, suffix=".tmp")
    with os.fdopen(fd, "w") as f:
        json.dump(config, f, indent=4)
    os.chmod(tmp, CONFIG_FILE.stat().st_mode)  # keep the original permissions
    os.replace(tmp, CONFIG_FILE)


def status(config):
    """State shown by the dashboard, returned after every change."""
    modes = {key: config["channel_list"].get(key, "allow") for key, _, _ in CHANNELS}
    http_blocked = config["http_setting"] != "allow"
    return {
        "modes": modes,
        "http_blocked": http_blocked,
        "secure_defaults": http_blocked and all(m == SECURE_MODE for m in modes.values()),
    }


def read_json_body(request):
    try:
        return json.loads(request.body)
    except ValueError:
        return {}


def error(message):
    return JsonResponse({"error": message}, status=400)


# ---------------------------------------------------------------- pages

def index(request):
    config = load_config()
    channels = [
        {"key": key, "name": name, "subtitle": subtitle, "mode": config["channel_list"].get(key, "allow")}
        for key, name, subtitle in CHANNELS
    ]
    blocked = config.get("blocked_requests", {})
    return render(request, "configDashboard/index.html", {
        "page": "dashboard", "page_title": "Dashboard",
        "channels": channels,
        "modes": MODES,
        "status": status(config),
        "blocked_requests": {key: blocked.get(key, [0] * 12) for key, _, _ in CHANNELS},
        "channel_names": {key: name for key, name, _ in CHANNELS},
    })


def blocklist(request):
    config = load_config()
    channel_lists = []
    for key, name, _ in CHANNELS:
        path = TOOL_DIR / "blocklists" / f"{key}.txt"
        domains = path.read_text().split() if path.exists() else []
        channel_lists.append({"name": name, "domains": domains})
    return render(request, "configDashboard/blocklist.html", {
        "page": "blocklist", "page_title": "Blocklist",
        "custom_domains": config["custom_domains"],
        "channel_lists": channel_lists,
    })


def about(request):
    return render(request, "configDashboard/about.html", {"page": "about", "page_title": "About", "modes": MODES})


# ---------------------------------------------------------------- API

@require_POST
def update_settings(request):
    """{"channel": key, "mode": mode} | {"http": "allow"|"block"} | {"secure_defaults": true}"""
    body = read_json_body(request)
    config = load_config()

    if "channel" in body:
        if body["channel"] not in config["channel_list"] or body.get("mode") not in MODES:
            return error("Unknown channel or mode")
        config["channel_list"][body["channel"]] = body["mode"]
    elif "http" in body:
        if body["http"] not in ("allow", "block"):
            return error("HTTP setting must be allow or block")
        config["http_setting"] = body["http"]
    elif body.get("secure_defaults"):
        for key in config["channel_list"]:
            config["channel_list"][key] = SECURE_MODE
        config["http_setting"] = "block"
    else:
        return error("Nothing to change")

    save_config(config)
    return JsonResponse(status(config))


@require_POST
def update_blocklist(request):
    """{"add": domain} | {"remove": domain} -> {"domains": [...]}"""
    body = read_json_body(request)
    config = load_config()
    domains = config["custom_domains"]

    if "add" in body:
        domain = str(body["add"]).strip().lower()
        for prefix in ("https://", "http://"):
            domain = domain.removeprefix(prefix)
        domain = domain.split("/")[0]
        if not DOMAIN_RE.match(domain):
            return error(f"“{domain}” is not a valid domain")
        if domain in domains:
            return error(f"{domain} is already blocked")
        iptables("-A", drop_string_rule("INPUT", domain, network_interface()))
        domains.append(domain)
    elif "remove" in body:
        domain = body["remove"]
        if domain not in domains:
            return error(f"{domain} is not in the list")
        iptables("-D", drop_string_rule("INPUT", domain, network_interface()))
        domains.remove(domain)
    else:
        return error("Nothing to change")

    save_config(config)
    return JsonResponse({"domains": domains})
