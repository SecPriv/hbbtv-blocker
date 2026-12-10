"""Step 5: list the hosts each channel contacted before consent was given.

Hosts in the exclusion list (step 4's output by default) and any Netflix or Amazon
Video host are dropped, as they come from the TV and not from the HbbTV app.
tv_background_domains_italy.txt is the hand-checked list used for the Italian channels.

Reads:  results/full_analysis/<channel>.json, the exclusion list
Writes: results/domains_before_consent/<channel>.json   [host, ...]
"""

from pathlib import Path

from common import channels_arg, load_json, new_parser, read_list, results_arg, save_json, select_channels

# Hosts containing any of these come from streaming apps preinstalled on the TV.
EXCLUDED_SUBSTRINGS = ["netflix", "amazonvideo"]


def main():
    parser = new_parser(__doc__)
    results_arg(parser)
    channels_arg(parser)
    parser.add_argument("--exclude", type=Path,
                        help="file with hosts to ignore (default: results/tv_background_domains.txt)")
    args = parser.parse_args()

    exclude = set(read_list(args.exclude or args.results / "tv_background_domains.txt"))

    for channel in select_channels(args.channels, args.results / "full_analysis"):
        domains = load_json(args.results / "full_analysis" / f"{channel}.json")
        before_consent = [
            host for host, entry in domains.items()
            if "before_consent" in entry["consent_status"]
            and host not in exclude
            and not any(s in host for s in EXCLUDED_SUBSTRINGS)
        ]
        save_json(before_consent, args.results / "domains_before_consent" / f"{channel}.json")
        print(f"{channel}: {len(before_consent)} hosts before consent")


if __name__ == "__main__":
    main()
