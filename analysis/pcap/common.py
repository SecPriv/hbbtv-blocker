"""Shared helpers for the PCAP analysis pipeline (steps 01-08).

Capture layout (``--pcaps``), one entry per channel; both forms may be mixed:

    pcaps/rai.pcapng                  one 90-minute capture; the consent phase of a
                                      packet is derived from its timestamp
    pcaps/rai/rai_1.pcapng ... _4     four captures, one per consent phase

Results layout (``--results``, default ``results/``), filled in step by step:

    dns_mapping/<channel>.json        01  {ip: domain}
    consent_status/<channel>.json     02  {ip: [phase, ...]}
    full_analysis/<channel>.json      03  {domain: {"ip": [...], "consent_status": [...]}}
    tv_background_domains.txt         04  domains contacted in many channels (TV, not app)
    domains_before_consent/<ch>.json  05  [domain, ...]
    blocklist_matches/easylist.json   06  {channel: [domain, ...]}
    blocklist_matches/pihole.json     07  {channel: [domain, ...]}
    periodic_requests/<channel>.json  08  {domain: {"occurrences", "average", "stdev"}}
"""

import argparse
import json
import re
from pathlib import Path

# Consent phases, in the order of the measurement protocol (docs/measurement_guidelines.md).
PHASES = ["before_consent", "consent_given", "consent_revoked", "consent_again"]

# Single-capture protocol: 20 + 40 + 15 + 15 minutes. Upper bound (seconds since capture start) per phase.
PHASE_ENDS = [(20 * 60, "before_consent"), (60 * 60, "consent_given"), (75 * 60, "consent_revoked")]

PCAP_SUFFIXES = {".pcap", ".pcapng"}
PART_SUFFIX = re.compile(r"_([1-4])$")


def phase_at(seconds):
    """Consent phase of a packet captured `seconds` after the start of a single capture."""
    for end, phase in PHASE_ENDS:
        if seconds < end:
            return phase
    return "consent_again"


def phase_of_part(capture):
    """Consent phase of a four-part capture file, from its _1.._4 suffix."""
    match = PART_SUFFIX.search(capture.stem)
    if not match:
        raise ValueError(f"{capture}: four-part captures must end in _1, _2, _3 or _4")
    return PHASES[int(match.group(1)) - 1]


def find_captures(pcap_dir):
    """Return {channel: [capture, ...]}; one capture for a single file, several for a folder."""
    captures = {}
    for entry in sorted(Path(pcap_dir).iterdir()):
        if entry.is_file() and entry.suffix in PCAP_SUFFIXES:
            captures[entry.stem] = [entry]
        elif entry.is_dir():
            parts = sorted(p for p in entry.iterdir() if p.suffix in PCAP_SUFFIXES)
            if parts:
                captures[entry.name] = parts
    return captures


def read_packets(capture, display_filter):
    """Yield the packets of `capture` matching a Wireshark display filter."""
    import pyshark  # imported lazily: only the capture-reading steps need tshark

    cap = pyshark.FileCapture(str(capture), display_filter=display_filter, keep_packets=False)
    try:
        yield from cap
    finally:
        cap.close()


def source_ip(packet):
    """Source IPv4/IPv6 address of a packet, or None."""
    if "IP" in packet:
        return packet.ip.src
    if "IPV6" in packet:
        return packet.ipv6.src
    return None


def field_values(layer, name):
    """All values of a (possibly repeated) field, e.g. every A record of a DNS answer."""
    field = layer.get_field(name)
    return [f.show for f in field.all_fields] if field is not None else []


def load_json(path):
    with open(path) as f:
        return json.load(f)


def save_json(data, path):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w") as f:
        json.dump(data, f, indent=2)


def read_list(path):
    """Non-empty, non-comment (#) lines of a text file."""
    with open(path) as f:
        return [line.strip() for line in f if line.strip() and not line.startswith("#")]


def results_arg(parser):
    parser.add_argument("--results", type=Path, default=Path("results"),
                        help="results folder (default: results/)")


def channels_arg(parser):
    parser.add_argument("--channels", nargs="+",
                        help="channels to process (default: every channel found in the input folder)")


def pcaps_arg(parser):
    parser.add_argument("--pcaps", type=Path, required=True,
                        help="folder with one capture or one folder of four captures per channel")


def select_channels(requested, folder):
    """`requested` channels, or every <channel>.json found in `folder`."""
    if requested:
        return requested
    channels = sorted(p.stem for p in Path(folder).glob("*.json"))
    if not channels:
        raise SystemExit(f"No <channel>.json files in {folder}: run the previous step first.")
    return channels


def new_parser(doc):
    return argparse.ArgumentParser(description=doc, formatter_class=argparse.RawDescriptionHelpFormatter)
