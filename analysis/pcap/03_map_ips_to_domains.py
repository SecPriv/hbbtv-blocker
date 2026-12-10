"""Step 3: combine steps 1 and 2 into per-domain consent phases.

IPs without a DNS answer are kept under the IP itself.

Reads:  results/dns_mapping/<channel>.json, results/consent_status/<channel>.json
Writes: results/full_analysis/<channel>.json
        {"example.com": {"ip": ["192.0.2.1"], "consent_status": ["before_consent", ...]}}
"""

from common import channels_arg, load_json, new_parser, results_arg, save_json, select_channels


def merge(dns_map, phases_by_ip):
    domains = {}
    for ip, phases in phases_by_ip.items():
        entry = domains.setdefault(dns_map.get(ip, ip), {"ip": [], "consent_status": []})
        entry["ip"].append(ip)
        entry["consent_status"] += [p for p in phases if p not in entry["consent_status"]]
    return domains


def main():
    parser = new_parser(__doc__)
    results_arg(parser)
    channels_arg(parser)
    args = parser.parse_args()

    for channel in select_channels(args.channels, args.results / "consent_status"):
        dns_map = load_json(args.results / "dns_mapping" / f"{channel}.json")
        phases_by_ip = load_json(args.results / "consent_status" / f"{channel}.json")
        domains = merge(dns_map, phases_by_ip)
        save_json(domains, args.results / "full_analysis" / f"{channel}.json")

        before = [d for d, entry in domains.items() if "before_consent" in entry["consent_status"]]
        print(f"{channel}: {len(before)} hosts contacted before consent: {before}")


if __name__ == "__main__":
    main()
