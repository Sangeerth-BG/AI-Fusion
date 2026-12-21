import json
from pathlib import Path


def assess(label, score, features, policy=None):
    policy = policy or json.loads((Path(__file__).resolve().parents[2] / "risk_policy.json").read_text())
    name = label.lower().strip()
    if name in {"normal", "benign"}:
        return {"risk_score": 0, "severity": "Low", "create_alert": False,
                "reason": "Predicted normal; no alert under configured policy", "policy": policy["version"]}
    matches = [(len(k), v, k) for k, v in policy["base_scores"].items() if k in name and k not in {"normal", "benign"}]
    base = max(matches)[1] if matches else policy["unknown_attack_base"]
    modifier = max(0, min(1, float(score or 0))) * policy["score_modifier_max"]
    syn = features.get("syn_flag_count", 0) or 0
    ack = features.get("ack_flag_count", 0) or 0
    evidence = policy["syn_evidence_modifier"] if syn >= 10 and syn > 3 * max(ack, 1) else 0
    risk = round(min(100, base + modifier + evidence), 2)
    severity = next(name for name, threshold in sorted(policy["thresholds"].items(), key=lambda kv: kv[1], reverse=True) if risk >= threshold)
    return {"risk_score": risk, "severity": severity, "create_alert": risk >= policy["alert_minimum"],
            "reason": f"Category policy base {base}; model score modifier {modifier:.2f}; SYN/ACK evidence modifier {evidence}. This is a triage score, not a confirmed incident.",
            "policy": policy["version"]}
