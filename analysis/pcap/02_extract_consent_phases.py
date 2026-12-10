"""Step 2: record in which consent phase(s) each IP sent HTTP or TLS traffic.

The phase of a packet comes from its timestamp for a single 90-minute capture
(0-20 min before_consent, 20-60 consent_given, 60-75 consent_revoked, then consent_again),
or from the _1.._4 suffix of the file for four-part captures.

Reads:  --pcaps/<channel>.pcapng  or  --pcaps/<channel>/<channel>_[1-4].pcapng
Writes: results/consent_status/<channel>.json   {ip: [phase, ...]}

Example:
    python3 02_extract_consent_phases.py --pcaps ~/captures/italy
"""

from common import (channels_arg, find_captures, new_parser, pcaps_arg, phase_at, phase_of_part,
                    read_packets, results_arg, save_json, source_ip)


def consent_phases(captures):
    phases_by_ip = {}
    single_capture = len(captures) == 1
    for capture in captures:
        print("  reading", capture.name)
        part_phase = None if single_capture else phase_of_part(capture)
        for packet in read_packets(capture, "http or tls"):
            ip = source_ip(packet)
            if ip is None:
                continue
            phase = part_phase or phase_at(float(packet.frame_info.time_relative))
            phases = phases_by_ip.setdefault(ip, [])
            if phase not in phases:
                phases.append(phase)
    return phases_by_ip


def main():
    parser = new_parser(__doc__)
    pcaps_arg(parser)
    results_arg(parser)
    channels_arg(parser)
    args = parser.parse_args()

    captures = find_captures(args.pcaps)
    for channel in args.channels or captures:
        print("Channel", channel)
        save_json(consent_phases(captures[channel]), args.results / "consent_status" / f"{channel}.json")


if __name__ == "__main__":
    main()
