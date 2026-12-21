"""Causal authentication features shared by training and inference. All times UTC."""
from datetime import datetime, timedelta
from statistics import median
import math

FEATURES = ["hour_distance", "new_device", "new_ip", "new_location", "attempts",
            "hourly_frequency_ratio", "failure", "success_after_failures"]
DEFAULTS = {"minimum_history": 5, "unusual_hours": 4, "failure_limit": 3,
            "frequency_ratio": 3, "risk_threshold": 40}
ATTRIBUTES = ("device_id", "ip_address", "location")


def observation(row):
    stamp = datetime.fromisoformat(str(row["login_timestamp"]).replace("Z", "+00:00"))
    if stamp.utcoffset() is None:
        raise ValueError("Timestamp needs a UTC offset")
    from datetime import timezone
    stamp = stamp.astimezone(timezone.utc)
    return {"time": stamp.timestamp(), "hour": stamp.hour + stamp.minute / 60,
            "device_id": row.get("device_id"), "ip_address": row.get("ip_address"),
            "location": "/".join(filter(None, [row.get("country"), row.get("city")])) or None,
            "status": row["login_status"]}


def features(current, history, attempts, policy):
    prior = [h for h in history if h["time"] < current["time"]]
    baseline = [h for h in prior if h["status"] == "success"]
    ready = len(baseline) >= policy["minimum_history"]
    recent = [h for h in prior if current["time"] - h["time"] <= 3600]
    failures = 0
    for h in reversed(recent):
        if h["status"] == "success":
            break
        failures += 1
    failed = current["status"] == "failure"
    attempts = max(attempts, failures + int(failed))
    distance = median(min(abs(h["hour"] - current["hour"]), 24 - abs(h["hour"] - current["hour"]))
                      for h in baseline) if ready else 0
    novel = []
    for field in ATTRIBUTES:
        known = {h[field] for h in baseline if h[field]}
        novel.append(int(bool(ready and known and current[field] and current[field] not in known)))
    buckets = {}
    for h in prior:
        key = int(h["time"] // 3600)
        buckets[key] = buckets.get(key, 0) + 1
    frequency = (1 + len(recent)) / max(1, median(buckets.values())) if ready else 0
    return [distance, *novel, attempts, frequency, int(failed), int(not failed and attempts >= policy["failure_limit"])], len(baseline)


def assess(vector, baseline_count, anomaly, cutoff, policy):
    hour, device, ip, location, attempts, frequency, failed, recovery = vector
    checks = [
        (failed and attempts >= policy["failure_limit"], "Repeated failed attempts", 45),
        (hour >= policy["unusual_hours"], "Login outside usual hours", 30),
        (device, "Unfamiliar device", 25), (ip, "Unfamiliar IP address", 20),
        (location, "Unfamiliar location", 25),
        (frequency >= policy["frequency_ratio"], "Abnormal login frequency", 40),
        (recovery, "Success after multiple failures", 50),
        (not failed and device and (ip or location), "Possible account compromise", 35),
    ]
    rules = [name for active, name, weight in checks if active]
    outlier = anomaly >= cutoff
    risk = min(100, sum(weight for active, name, weight in checks if active) + (40 if outlier else 0))
    suspicious = risk >= policy["risk_threshold"]
    return {"classification": "suspicious" if suspicious else "normal", "risk_score": risk,
            "anomaly_score": float(anomaly), "severity": "Critical" if risk >= 85 else "High" if risk >= 65 else "Medium" if suspicious else "Low",
            "rules": rules, "reasons": rules + (["Isolation Forest score exceeded validation threshold"] if outlier else []),
            "evidence": dict(zip(FEATURES, vector)) | {"prior_successes": baseline_count, "model_threshold": cutoff,
                "insufficient_history": baseline_count < policy["minimum_history"]},
            "recommendation": "Review recent attempts and confirm activity with the user. If unauthorized, revoke sessions and reset credentials." if suspicious else "Continue monitoring subsequent logins."}

