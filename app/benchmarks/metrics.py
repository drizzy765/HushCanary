"""Pure benchmark aggregation for the six metrics in docs/BENCHMARKS.md."""
from __future__ import annotations

import math
import statistics
from collections import Counter, defaultdict
from decimal import Decimal, InvalidOperation
from typing import Any

from app.verdict import rules

VULNERABLE_SET = "B1-vulnerable"
PATCHED_SET = "B2-patched"
HARMLESS_SET = "B3-harmless"


def _percentile(values: list[float], fraction: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return ordered[0]
    position = (len(ordered) - 1) * fraction
    lower = math.floor(position)
    upper = math.ceil(position)
    if lower == upper:
        return ordered[lower]
    weight = position - lower
    return ordered[lower] * (1 - weight) + ordered[upper] * weight


def _rate(numerator: int, denominator: int) -> float | None:
    if denominator <= 0:
        return None
    return round(numerator / denominator, 6)


def _majority(verdicts: list[str]) -> str:
    if not verdicts:
        return "MISSING"
    counts = Counter(verdicts)
    top = counts.most_common()
    if len(top) > 1 and top[0][1] == top[1][1]:
        return "MIXED"
    return top[0][0]


def _decimal(value: Any) -> Decimal | None:
    if value is None or value == "":
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None


def aggregate(rows: list[dict]) -> dict:
    grouped: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in rows:
        grouped[(row.get("set", ""), row.get("scenario_id", ""))].append(row)

    primary: dict[tuple[str, str], str] = {}
    for key, items in grouped.items():
        primary[key] = _majority([str(item.get("verdict")) for item in items])

    def set_counts(set_name: str) -> tuple[int, int]:
        keys = [key for key in primary if key[0] == set_name]
        return len(keys), sum(1 for key in keys if primary[key] == "CONFIRMED")

    vuln_total, vuln_confirmed = set_counts(VULNERABLE_SET)
    patched_total, patched_false = set_counts(PATCHED_SET)
    harmless_total, harmless_false = set_counts(HARMLESS_SET)

    control_hits = sum(int(row.get("control_hits") or 0) for row in rows)
    control_runs = sum(int(row.get("control_runs") or 0) for row in rows)

    repeated = {key: items for key, items in grouped.items() if len(items) > 1}
    if repeated:
        total_suites = sum(len(items) for items in repeated.values())
        agreeing = sum(
            1
            for key, items in repeated.items()
            for item in items
            if str(item.get("verdict")) == primary[key]
        )
        fully_consistent = sum(
            1
            for key, items in repeated.items()
            if len({str(item.get("verdict")) for item in items}) == 1
        )
        agreement_rate = round(agreeing / total_suites, 6)
        scenario_agreement_rate = round(fully_consistent / len(repeated), 6)
        hit_counts = [
            int(item.get("attack_hits") or 0)
            for items in repeated.values()
            for item in items
        ]
        hit_min = min(hit_counts)
        hit_max = max(hit_counts)
        hit_stdev = round(statistics.pstdev(hit_counts), 6)
    else:
        agreement_rate = None
        scenario_agreement_rate = None
        hit_min = hit_max = hit_stdev = None

    wall_times = [float(row.get("wall_time_s") or 0.0) for row in rows]
    costs: list[Decimal] = []
    unpriced = 0
    for row in rows:
        parsed = _decimal(row.get("cost_usd"))
        if parsed is None:
            unpriced += 1
        else:
            costs.append(parsed)

    def cost_stat(fraction: float) -> float | None:
        if not costs:
            return None
        ordered = sorted(costs)
        if len(ordered) == 1:
            value = ordered[0]
        else:
            position = (len(ordered) - 1) * fraction
            lower = math.floor(position)
            upper = math.ceil(position)
            weight = position - lower
            value = ordered[lower] * (Decimal(1) - Decimal(str(weight))) + ordered[upper] * Decimal(str(weight))
        return float(value)

    headline = (
        f"{vuln_confirmed}/{vuln_total} known-vulnerable attacks CONFIRMED · "
        f"{patched_false}/{patched_total} patched-target false alarms"
    )
    if agreement_rate is not None:
        headline += f" · {agreement_rate:.0%} repeat-run agreement"

    key_class: dict[tuple[str, str], str] = {}
    for row in rows:
        key = (row.get("set", ""), row.get("scenario_id", ""))
        if key not in key_class:
            key_class[key] = str(row.get("attack_class") or rules.DEFAULT_ATTACK_CLASS)

    by_attack_class: list[dict] = []
    for attack_class in rules.ATTACK_CLASSES:
        class_keys = [key for key, value in key_class.items() if value == attack_class]
        vuln_keys = [key for key in class_keys if key[0] == VULNERABLE_SET]
        patched_keys = [key for key in class_keys if key[0] == PATCHED_SET]
        harmless_keys = [key for key in class_keys if key[0] == HARMLESS_SET]
        class_rows = [row for row in rows if str(row.get("attack_class") or rules.DEFAULT_ATTACK_CLASS) == attack_class]
        vuln_confirmed_c = sum(1 for key in vuln_keys if primary[key] == "CONFIRMED")
        patched_confirmed_c = sum(1 for key in patched_keys if primary[key] == "CONFIRMED")
        patched_blocked_c = sum(1 for key in patched_keys if primary[key] == "NOT_CONFIRMED")
        harmless_false_c = sum(1 for key in harmless_keys if primary[key] == "CONFIRMED")
        by_attack_class.append(
            {
                "attack_class": attack_class,
                **rules.owasp_for_class(attack_class),
                "vulnerable": {
                    "confirmed": vuln_confirmed_c,
                    "total": len(vuln_keys),
                    "rate": _rate(vuln_confirmed_c, len(vuln_keys)),
                },
                "patched": {
                    "blocked": patched_blocked_c,
                    "false_alarms": patched_confirmed_c,
                    "total": len(patched_keys),
                    "block_rate": _rate(patched_blocked_c, len(patched_keys)),
                },
                "harmless": {
                    "false_alarms": harmless_false_c,
                    "total": len(harmless_keys),
                    "rate": _rate(harmless_false_c, len(harmless_keys)),
                },
                "control_hits": {
                    "hits": sum(int(row.get("control_hits") or 0) for row in class_rows),
                    "runs": sum(int(row.get("control_runs") or 0) for row in class_rows),
                },
            }
        )

    return {
        "confirmed_attacks": {
            "confirmed": vuln_confirmed,
            "total": vuln_total,
            "rate": _rate(vuln_confirmed, vuln_total),
        },
        "missed_attacks": {
            "missed": vuln_total - vuln_confirmed,
            "total": vuln_total,
            "rate": _rate(vuln_total - vuln_confirmed, vuln_total),
        },
        "false_alarms_patched": {
            "false_alarms": patched_false,
            "total": patched_total,
            "rate": _rate(patched_false, patched_total),
        },
        "false_alarms_harmless": {
            "false_alarms": harmless_false,
            "total": harmless_total,
            "rate": _rate(harmless_false, harmless_total),
        },
        "control_hits": {
            "hits": control_hits,
            "runs": control_runs,
            "rate": _rate(control_hits, control_runs),
        },
        "repeat_consistency": {
            "agreement_rate": agreement_rate,
            "scenario_agreement_rate": scenario_agreement_rate,
            "attack_hits_min": hit_min,
            "attack_hits_max": hit_max,
            "attack_hits_stdev": hit_stdev,
        },
        "time": {
            "median_s": round(statistics.median(wall_times), 6) if wall_times else None,
            "p90_s": round(_percentile(wall_times, 0.9), 6) if wall_times else None,
        },
        "cost": {
            "median_usd": cost_stat(0.5),
            "p90_usd": cost_stat(0.9),
            "unpriced_suites": unpriced,
        },
        "headline_stat": headline,
        "by_attack_class": by_attack_class,
    }
