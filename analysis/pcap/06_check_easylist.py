"""Step 6: check which hosts contacted before consent are blocked by EasyList.

Accepts any number of EasyList-format files or folders of them, plain text or
.xz-compressed (e.g. the archived historical lists). A host counts as blocked if
any list blocks it, either as "http://<host>" or as the bare host.

Reads:  results/domains_before_consent/<channel>.json, the lists
Writes: results/blocklist_matches/easylist.json   {channel: [blocked host, ...]}

Example:
    python3 06_check_easylist.py --lists easylist_archive/ easylist_annoyance_27_05_2022.txt
"""

import lzma
from pathlib import Path

from adblockparser import AdblockRules

from common import channels_arg, load_json, new_parser, results_arg, save_json, select_channels


def list_files(paths):
    for path in paths:
        yield from sorted(p for p in path.iterdir() if p.is_file()) if path.is_dir() else [path]


def read_rules(path):
    opener = lzma.open if path.suffix == ".xz" else open
    with opener(path, mode="rt", encoding="utf-8") as f:
        return AdblockRules([line.strip() for line in f])


def main():
    parser = new_parser(__doc__)
    results_arg(parser)
    channels_arg(parser)
    parser.add_argument("--lists", type=Path, nargs="+", required=True, help="EasyList files or folders")
    args = parser.parse_args()

    channels = select_channels(args.channels, args.results / "domains_before_consent")
    hosts = {ch: load_json(args.results / "domains_before_consent" / f"{ch}.json") for ch in channels}
    blocked = {ch: set() for ch in channels}

    for list_file in list_files(args.lists):
        print("Loading", list_file)
        rules = read_rules(list_file)
        for channel in channels:
            blocked[channel].update(
                h for h in hosts[channel] if rules.should_block("http://" + h) or rules.should_block(h))

    result = {ch: sorted(blocked[ch]) for ch in channels}
    for channel, matches in result.items():
        print(f"{channel}: {len(matches)} blocked: {matches}")
    save_json(result, args.results / "blocklist_matches" / "easylist.json")


if __name__ == "__main__":
    main()
