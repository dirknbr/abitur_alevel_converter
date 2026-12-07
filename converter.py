#!/usr/bin/env python3
"""Bidirectional German Abitur <-> UK A-Level percentile converter.

Uses official public data:
  - Germany: KMK Schnellmeldung Abiturnoten 2025 (all 16 Bundeslaender)
  - UK (England): DfE 16 to 19 Performance API (2024/25 & 2025/26)

Examples:
  python3 converter.py --abitur 1.6
  python3 converter.py --abitur 1.8 --region BY
  python3 converter.py --alevels A*,A,B
  python3 converter.py --alevels A,A,A --region TH --cohort all
  python3 converter.py --single-alevel A*
"""

from __future__ import annotations

import argparse
import json
import pathlib
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

DATA_PATH = pathlib.Path(__file__).parent / "data" / "converter_data.json"
GRADE_PTS = {"A*": 56, "A": 48, "B": 40, "C": 32, "D": 24, "E": 16, "U": 0}


@dataclass(frozen=True)
class Bin:
    label: str
    num: Optional[float]
    count: int
    start: float
    end: float
    mid: float
    is_tail: bool = False

    @property
    def percentile(self) -> float:
        return 100.0 * (1.0 - self.mid)


def load_data(path: pathlib.Path = DATA_PATH) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_cdf(items: Sequence[Tuple[str, Optional[float], int, bool]]) -> Tuple[int, List[Bin]]:
    total = sum(c for _, _, c, _ in items)
    bins: List[Bin] = []
    cum = 0
    for label, num, count, is_tail in items:
        start = cum / total if total else 0.0
        cum += count
        end = cum / total if total else 1.0
        bins.append(Bin(label=label, num=num, count=count, start=start, end=end, mid=(start + end) / 2.0, is_tail=is_tail))
    return total, bins


def get_de_cdf(data: dict, region: str = "DE", cohort: str = "passing") -> Tuple[int, List[Bin]]:
    reg = data["kmk_regions"][region]
    items: List[Tuple[str, Optional[float], int, bool]] = [
        (g, float(g), c, False) for g, c in zip(data["kmk_grades"], reg["counts"])
    ]
    if cohort == "all":
        items.append(("Fail", None, reg["failed"], True))
    return build_cdf(items)


def get_uk_cdf(data: dict, mode: str = "3alevel", year: str = "2024/25", cohort: str = "passing") -> Tuple[int, List[Bin]]:
    if mode == "3alevel":
        raw = data["uk_3alevel"][year]
        items: List[Tuple[str, Optional[float], int, bool]] = [
            (b["code"], float(b["pts"]), c, False) for b, c in zip(data["uk_bands"], raw["counts"])
        ]
        if cohort == "all":
            items.append(("<EEE", None, raw["below48"], True))
        return build_cdf(items)
    raw = data["uk_single"][year]
    items = [
        (g, float(GRADE_PTS[g]), c, False) for g, c in zip(data["uk_single_grades"], raw["counts"])
    ]
    if cohort == "all":
        items.append(("U/Q", None, raw["unclassified"], True))
    return build_cdf(items)


def find_bin_at(top_share: float, bins: Sequence[Bin]) -> Bin:
    t = max(0.0, min(1.0, top_share))
    for b in bins:
        if b.count > 0 and t <= b.end + 1e-12:
            return b
    for b in reversed(bins):
        if b.count > 0:
            return b
    return bins[0]


def interp_numeric(top_share: float, bins: Sequence[Bin]) -> Optional[float]:
    valid = [b for b in bins if b.num is not None and b.count > 0]
    if not valid:
        return None
    if top_share <= valid[0].mid:
        return valid[0].num
    if top_share >= valid[-1].mid:
        return valid[-1].num
    for a, b in zip(valid, valid[1:]):
        if a.mid <= top_share <= b.mid:
            span = b.mid - a.mid
            w = (top_share - a.mid) / span if span > 0 else 0.0
            return a.num + w * (b.num - a.num)
    return valid[-1].num


def abitur_to_alevel(
    mark: float,
    region: str = "DE",
    mode: str = "3alevel",
    year: str = "2024/25",
    cohort: str = "passing",
    data: Optional[dict] = None,
) -> dict:
    data = data or load_data()
    g_str = f"{mark:.1f}"
    if g_str not in data["kmk_grades"]:
        raise ValueError(f"Abitur mark must be between 1.0 and 4.0 in 0.1 steps; got {mark}")
    de_n, de_bins = get_de_cdf(data, region=region, cohort=cohort)
    uk_n, uk_bins = get_uk_cdf(data, mode=mode, year=year, cohort=cohort)
    src = de_bins[data["kmk_grades"].index(g_str)]
    tgt = find_bin_at(src.mid, uk_bins)
    lo = find_bin_at(src.start + 1e-9, uk_bins)
    hi = find_bin_at(max(src.start, src.end - 1e-9), uk_bins)
    return {
        "input_abitur": g_str,
        "region": region,
        "cohort": cohort,
        "uk_mode": mode,
        "uk_year": year,
        "top_share_mid": src.mid,
        "top_share_range": (src.start, src.end),
        "percentile": src.percentile,
        "equivalent_uk": tgt.label,
        "interpolated_ucas": interp_numeric(src.mid, uk_bins),
        "overlapping_uk_range": (lo.label, hi.label),
        "de_cohort_n": de_n,
        "uk_cohort_n": uk_n,
    }


def alevel_to_abitur(
    grades: Sequence[str],
    region: str = "DE",
    mode: str = "3alevel",
    year: str = "2024/25",
    cohort: str = "passing",
    data: Optional[dict] = None,
) -> dict:
    data = data or load_data()
    de_n, de_bins = get_de_cdf(data, region=region, cohort=cohort)
    uk_n, uk_bins = get_uk_cdf(data, mode=mode, year=year, cohort=cohort)

    if mode == "3alevel":
        if len(grades) != 3:
            raise ValueError("Provide exactly 3 A-level grades (e.g. A*,A,A)")
        pts = sum(GRADE_PTS[g.strip().upper()] for g in grades)
        band_idx = next((i for i, b in enumerate(data["uk_bands"]) if b["pts"] == pts), -1)
        if band_idx >= 0:
            src = uk_bins[band_idx]
        elif cohort == "all":
            src = uk_bins[-1]
        else:
            src = Bin(label="<EEE", num=float(pts), count=0, start=1.0, end=1.0, mid=1.0, is_tail=True)
    else:
        g = grades[0].strip().upper()
        if g not in data["uk_single_grades"]:
            raise ValueError(f"Single A-level grade must be one of {data['uk_single_grades']}; got {g}")
        src = uk_bins[data["uk_single_grades"].index(g)]

    tgt = find_bin_at(src.mid, de_bins)
    lo = find_bin_at(src.start + 1e-9, de_bins)
    hi = find_bin_at(max(src.start, src.end - 1e-9), de_bins)
    return {
        "input_uk": ",".join(g.strip().upper() for g in grades),
        "matched_uk_band": src.label,
        "region": region,
        "cohort": cohort,
        "uk_mode": mode,
        "uk_year": year,
        "top_share_mid": src.mid,
        "top_share_range": (src.start, src.end),
        "percentile": src.percentile,
        "equivalent_abitur": tgt.label,
        "interpolated_abitur": interp_numeric(src.mid, de_bins),
        "overlapping_abitur_range": (lo.label, hi.label),
        "de_cohort_n": de_n,
        "uk_cohort_n": uk_n,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Percentile-based Abitur <-> UK A-Level converter")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--abitur", type=float, help="German Abitur mark (1.0 to 4.0)")
    group.add_argument("--alevels", type=str, help="3 A-level grades comma-separated, e.g. A*,A,A")
    group.add_argument("--single-alevel", type=str, help="Single A-level grade (A*, A, B, C, D, E)")
    parser.add_argument("--region", default="DE", help="DE (all states) or state code (BW, BY, BE, ..., TH)")
    parser.add_argument("--cohort", choices=["passing", "all"], default="passing")
    parser.add_argument("--uk-year", choices=["2024/25", "2025/26"], default="2024/25")
    parser.add_argument("--mode", choices=["3alevel", "single"], default="3alevel", help="Target UK mode when --abitur is given")
    args = parser.parse_args()

    if args.abitur is not None:
        res = abitur_to_alevel(args.abitur, region=args.region, mode=args.mode, year=args.uk_year, cohort=args.cohort)
    elif args.alevels is not None:
        res = alevel_to_abitur(args.alevels.split(","), region=args.region, mode="3alevel", year=args.uk_year, cohort=args.cohort)
    else:
        res = alevel_to_abitur([args.single_alevel], region=args.region, mode="single", year=args.uk_year, cohort=args.cohort)

    print(json.dumps(res, indent=2))


if __name__ == "__main__":
    main()
