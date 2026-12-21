"""Generate artificial fixtures. These are NOT CICIDS2017 or UNSW-NB15 records."""
from pathlib import Path
import argparse
import csv
import random


def generate(output="datasets/samples/synthetic_demo.csv", rows=300, seed=42):
    if rows < 60:
        raise ValueError("Use at least 60 fixture rows")
    rng = random.Random(seed)
    records = []
    for i in range(rows):
        category = ["Normal", "DoS", "Reconnaissance"][i % 3]
        duration = rng.uniform(.05, 20)
        packets = rng.randrange(5, 120) if category == "Normal" else rng.randrange(200, 1500)
        backward = rng.randrange(2, 100) if category == "Normal" else rng.randrange(0, 8)
        records.append({"flow_duration": duration, "total_fwd_packets": packets,
                        "total_bwd_packets": backward, "flow_packets_per_second": (packets + backward) / duration,
                        "protocol": "tcp" if category != "DoS" else "udp", "label": category})
    target = Path(output)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)
    print(f"Wrote {rows} SYNTHETIC DEMONSTRATION records to {target}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", default="datasets/samples/synthetic_demo.csv")
    parser.add_argument("--rows", type=int, default=300)
    args = parser.parse_args()
    generate(args.output, args.rows)
