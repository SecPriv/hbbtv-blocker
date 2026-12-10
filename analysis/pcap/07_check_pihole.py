"""Step 7: check which hosts contacted before consent appear in Pi-hole blocklists.

Matching modes:
  substring (default)  the host occurs anywhere in a list line, as in the published
                       analysis; "ads.example.com" also matches "ads.example.com.cdn.net"
  exact                the host is exactly one of the entries of a hosts-format list

Reads:  results/domains_before_consent/<channel>.json, the lists (files or folders)
Writes: results/blocklist_matches/pihole.json   {channel: [blocked host, ...]}

Example:
    python3 07_check_pihole.py --lists blocklists/pihole/
"""

from pathlib import Path

from common import channels_arg, load_json, new_parser, results_arg, save_json, select_channels


def list_files(paths):
    for path in paths:
        yield from sorted(p for p in path.iterdir() if p.is_file()) if path.is_dir() else [path]


def hosts_entries(text):
    """Every host of a hosts-format list ("0.0.0.0 ads.example.com" or "ads.example.com")."""
    entries = set()
    for line in text.splitlines():
        entries.update(line.split("#", 1)[0].split())
    return entries


def main():
    parser = new_parser(__doc__)
    results_arg(parser)
    channels_arg(parser)
    parser.add_argument("--lists", type=Path, nargs="+", required=True, help="Pi-hole list files or folders")
    parser.add_argument("--match", choices=["substring", "exact"], default="substring")
    args = parser.parse_args()

    texts = [p.read_text(errors="replace") for p in list_files(args.lists)]
    if args.match == "exact":
        entries = set().union(*map(hosts_entries, texts))
        is_listed = lambda host: host in entries
    else:
        is_listed = lambda host: any(host in text for text in texts)

    result = {}
    for channel in select_channels(args.channels, args.results / "domains_before_consent"):
        hosts = load_json(args.results / "domains_before_consent" / f"{channel}.json")
        result[channel] = sorted({h for h in hosts if is_listed(h)})
        print(f"{channel}: {len(result[channel])} blocked: {result[channel]}")
    save_json(result, args.results / "blocklist_matches" / "pihole.json")


if __name__ == "__main__":
    main()
