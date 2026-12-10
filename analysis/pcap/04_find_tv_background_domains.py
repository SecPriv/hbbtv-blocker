"""Step 4: find hosts contacted while watching many different channels.

Such hosts are most likely contacted by the Smart TV itself (OS updates, Netflix
app, ...) and not by the HbbTV app, so step 5 excludes them. Review the output
by hand before using it: a tracker embedded by many broadcasters also shows up here.

Reads:  results/full_analysis/<channel>.json
Writes: results/tv_background_domains.txt   one host per line
"""

from collections import Counter

from common import channels_arg, load_json, new_parser, results_arg, select_channels


def main():
    parser = new_parser(__doc__)
    results_arg(parser)
    channels_arg(parser)
    parser.add_argument("--min-channels", type=int, default=5,
                        help="minimum number of channels a host must appear in (default: 5)")
    args = parser.parse_args()

    channels = select_channels(args.channels, args.results / "full_analysis")
    counts = Counter()
    for channel in channels:
        counts.update(load_json(args.results / "full_analysis" / f"{channel}.json").keys())

    background = [host for host, n in counts.items() if n >= args.min_channels]

    output = args.results / "tv_background_domains.txt"
    output.write_text(
        f"# Hosts seen in at least {args.min_channels} of {len(channels)} channels\n"
        + "".join(host + "\n" for host in background))
    print(f"{len(background)} hosts written to {output}:")
    print(background)


if __name__ == "__main__":
    main()
