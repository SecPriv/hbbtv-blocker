# Analysis scripts

```
analysis/
├── pcap/        traffic analysis of the HbbTV channel captures (steps 01–08)
├── survey/      aggregation of the user-survey answers
└── benchmark/   page-load overhead of blocking
```

Install the dependencies with `python3 -m pip install -r ../requirements.txt`; the
pcap steps also need `tshark` (Wireshark's command-line tool).

## PCAP pipeline (`pcap/`)

Captures follow [`docs/measurement_guidelines.md`](../docs/measurement_guidelines.md): 90 minutes per
channel, split into four consent phases (`before_consent` 20 min, `consent_given`
40 min, `consent_revoked` 15 min, `consent_again` 15 min). Put one entry per channel
in a folder. Both forms may be mixed:

```
captures/rai.pcapng                       one capture, phases derived from time
captures/mediaset/mediaset_1.pcapng … _4  one capture per phase
```

Run the steps in order from `analysis/pcap/`. Each step reads the previous steps' output
from `--results` (default `results/`) and processes every channel unless
`--channels` is given. Run any step with `--help` for its options.

| Step | Script | Output in `results/` |
|---|---|---|
| 1 | `01_extract_dns_mapping.py --pcaps captures/` | `dns_mapping/<ch>.json`: IP → domain |
| 2 | `02_extract_consent_phases.py --pcaps captures/` | `consent_status/<ch>.json`: IP → phases with HTTP/TLS traffic |
| 3 | `03_map_ips_to_domains.py` | `full_analysis/<ch>.json`: domain → IPs, phases |
| 4 | `04_find_tv_background_domains.py` | `tv_background_domains.txt`: hosts seen in ≥ 5 channels (contacted by the TV itself, not the app). **Review it by hand.** |
| 5 | `05_extract_domains_before_consent.py` | `domains_before_consent/<ch>.json`: hosts contacted before consent, minus step 4's list (or `--exclude FILE`) |
| 6 | `06_check_easylist.py --lists LIST_OR_DIR …` | `blocklist_matches/easylist.json`: plain or `.xz` EasyList files |
| 7 | `07_check_pihole.py --lists LIST_OR_DIR …` | `blocklist_matches/pihole.json` (`--match exact` for strict host matching) |
| 8 | `08_detect_periodic_requests.py --pcaps captures/` | `periodic_requests/<ch>.json`: mean/stdev of the time between requests per host (needs step 1) |

`pcap/tv_background_domains_italy.txt` is the hand-checked exclusion list used for the
Italian channels: `05_extract_domains_before_consent.py --exclude tv_background_domains_italy.txt`.

## Survey (`survey/`)

```
python3 analyze_survey.py --v1 data_survey_2.csv \
    --v2 data_2022/data_hbbtv-privacy_2022-11-15_15-44.csv --out-dir results/
```

Sums the answers of both survey rounds (UTF-16 tab-separated exports) into one JSON
file per questionnaire page plus `data_all_merged.json`. The two exports order
their columns differently; `LAYOUT_V1` / `LAYOUT_V2` at the top of the script map
each question to its column.

## Benchmark (`benchmark/`)

```
python3 measure_load_times.py --output with_pihole.json      # blocking on
python3 measure_load_times.py --output without_pihole.json   # blocking off
```

Loads each HbbTV start page 100 times with curl and records the total time.
