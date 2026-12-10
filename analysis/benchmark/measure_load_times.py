"""Measure how long HbbTV app start pages take to load, to quantify the blocker's overhead.

Fetches each URL --runs times with curl (total transfer time, in seconds). Run it
once with and once without blocking (e.g. Pi-hole) enabled and compare the outputs.

Example:
    python3 measure_load_times.py --output results_with_pihole.json
    python3 measure_load_times.py --output results_without_pihole.json
"""

import argparse
import json
import subprocess
import time
from statistics import mean

DEFAULT_URLS = [
    "http://hbbtv.rds.radio",
    "https://ht.la7.it/index.php",
    "http://discovery.castoola.tv/realtime",
]


def load_time(url):
    out = subprocess.run(["curl", "-so", "/dev/null", "-w", "%{time_total}", url],
                         capture_output=True, text=True, check=True)
    return float(out.stdout)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--urls", nargs="+", default=DEFAULT_URLS)
    parser.add_argument("--runs", type=int, default=100)
    parser.add_argument("--interval", type=float, default=1.0, help="seconds between requests")
    parser.add_argument("--output", required=True, help="JSON file: {url: [seconds, ...]}")
    args = parser.parse_args()

    results = {}
    for url in args.urls:
        print("Measuring", url)
        results[url] = []
        for i in range(args.runs):
            results[url].append(load_time(url))
            if (i + 1) % 10 == 0:
                print(f"  {i + 1}/{args.runs} requests")
            time.sleep(args.interval)
        print(f"  mean {mean(results[url]):.3f} s")

    with open(args.output, "w") as f:
        json.dump(results, f, indent=2)


if __name__ == "__main__":
    main()
