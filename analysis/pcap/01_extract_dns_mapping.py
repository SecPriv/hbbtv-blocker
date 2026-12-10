"""Step 1: map every IP address seen in DNS answers to the domain that was queried.

Reads:  --pcaps/<channel>.pcapng  or  --pcaps/<channel>/<channel>_[1-4].pcapng
Writes: results/dns_mapping/<channel>.json   {ip: domain}

Example:
    python3 01_extract_dns_mapping.py --pcaps ~/captures/italy
"""

from common import (channels_arg, field_values, find_captures, new_parser, pcaps_arg,
                    read_packets, results_arg, save_json)


def dns_mapping(captures):
    mapping = {}
    for capture in captures:
        print("  reading", capture.name)
        for packet in read_packets(capture, "dns.flags.response == 1"):
            domain = packet.dns.get_field("qry_name")
            for ip in field_values(packet.dns, "a") + field_values(packet.dns, "aaaa"):
                mapping[ip] = str(domain)
    return mapping


def main():
    parser = new_parser(__doc__)
    pcaps_arg(parser)
    results_arg(parser)
    channels_arg(parser)
    args = parser.parse_args()

    captures = find_captures(args.pcaps)
    for channel in args.channels or captures:
        print("Channel", channel)
        save_json(dns_mapping(captures[channel]), args.results / "dns_mapping" / f"{channel}.json")


if __name__ == "__main__":
    main()
