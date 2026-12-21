"""Generate deterministic synthetic authentication events with per-user schedules."""
import csv
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path
from uuid import NAMESPACE_URL, uuid5

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "datasets/raw/UserBehaviour/synthetic_authentication.csv"


def generate(path=DATA):
    rng = random.Random(42)
    labels = ["normal"] * 8000 + ["suspicious"] * 2000
    rng.shuffle(labels)
    rows = []
    for i, label in enumerate(labels):
        user = i % 50
        odd = label == "suspicious"
        scenario = rng.randrange(5) if odd else -1
        hour = (user * 7 + rng.choice([-1, 0, 0, 1]) + (9 if scenario in (0, 3) else 0)) % 24
        stamp = datetime(2025, 1, 1, tzinfo=timezone.utc) + timedelta(days=i // 50, hours=hour, minutes=rng.randrange(60))
        away = scenario in (1, 3) or rng.random() < .015
        device = "tablet" if away else "desktop"
        country, city = ("GB", "London") if away else (("IN", "Delhi") if user % 2 else ("CA", "Ottawa"))
        failures = rng.randint(3, 8) if scenario in (2, 4) else int(rng.random() < .08)
        row = dict(event_id=str(uuid5(NAMESPACE_URL, f"fusion-synthetic/{i}")), user_id=f"synthetic-{user:02}",
                   login_timestamp=stamp.isoformat(), ip_address=f"192.0.2.{user+1}" if not away else f"198.51.100.{rng.randint(1,254)}",
                   device_id=f"{device}-{user}", device_type=device, browser="Safari" if away else "Firefox",
                   operating_system="iOS" if away else "Linux", country=country, city=city,
                   login_status="failure" if scenario == 2 or failures == 1 else "success",
                   failed_attempts=failures, label=label)
        rows.append(row)
    rows.sort(key=lambda r: r["login_timestamp"])
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


if __name__ == "__main__":
    if not DATA.exists():
        generate()
    print(DATA)

