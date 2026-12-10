"""Step 8: find hosts the TV contacts at regular intervals (heartbeats, tracking pixels).

For every host with more than --min-requests HTTP/TLS packets, report the mean and
standard deviation of the time between consecutive packets. A small standard
deviation relative to the mean suggests a timer-driven request. For four-part
captures, gaps are measured within each part only. Needs step 1 (DNS mapping) to
name hosts; without it, raw IPs are reported.

Reads:  --pcaps, results/dns_mapping/<channel>.json
Writes: results/periodic_requests/<channel>.json
        {host: {"occurrences": n, "average": seconds, "stdev": seconds}}
"""

from statistics import mean, stdev

from common import (channels_arg, find_captures, load_json, new_parser, pcaps_arg, read_packets,
                    results_arg, save_json, source_ip)


def request_gaps(capture, dns_map):
    """{host: [packet times]} for one capture, converted to gaps between consecutive packets."""
    times = {}
    for packet in read_packets(capture, "http or tls"):
        ip = source_ip(packet)
        if ip is not None:
            times.setdefault(dns_map.get(ip, ip), []).append(float(packet.frame_info.time_relative))
    return {host: [b - a for a, b in zip(t, t[1:])] for host, t in times.items()}


def main():
    parser = new_parser(__doc__)
    pcaps_arg(parser)
    results_arg(parser)
    channels_arg(parser)
    parser.add_argument("--min-requests", type=int, default=10,
                        help="ignore hosts with at most this many packets (default: 10)")
    args = parser.parse_args()

    captures = find_captures(args.pcaps)
    for channel in args.channels or captures:
        print("Channel", channel)
        dns_file = args.results / "dns_mapping" / f"{channel}.json"
        dns_map = load_json(dns_file) if dns_file.exists() else {}
        if not dns_map:
            print(f"  no DNS mapping in {dns_file}: reporting raw IPs")

        gaps, counts = {}, {}
        for capture in captures[channel]:
            print("  reading", capture.name)
            for host, host_gaps in request_gaps(capture, dns_map).items():
                gaps.setdefault(host, []).extend(host_gaps)
                counts[host] = counts.get(host, 0) + len(host_gaps) + 1

        periodic = {
            host: {"occurrences": counts[host], "average": mean(g), "stdev": stdev(g)}
            for host, g in gaps.items()
            if counts[host] > args.min_requests and len(g) >= 2
        }
        save_json(periodic, args.results / "periodic_requests" / f"{channel}.json")


if __name__ == "__main__":
    main()
