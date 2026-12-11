"""Evaluate full regression evidence; skipped tests require explicit review."""
import argparse
import xml.etree.ElementTree as ET
from pathlib import Path

def evaluate(path):
    root = ET.parse(path).getroot()
    cases = list(root.iter("testcase"))
    failed = sum(c.find("failure") is not None or c.find("error") is not None for c in cases)
    skipped = sum(c.find("skipped") is not None for c in cases)
    return len(cases), failed, skipped

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    try:
        total, failed, skipped = evaluate(args.report)
    except (OSError, ET.ParseError) as exc:
        print("HOLD: invalid or missing report:", exc)
        return 2
    print(f"Tests: {total}; failed/errors: {failed}; skipped: {skipped}")
    if total < 757 or failed or skipped:
        print("HOLD: fewer than 757 baseline cases, failures/errors, or skipped tests")
        return 1
    print("Automated evidence clean; Windows UAT and production integration review still required.")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
