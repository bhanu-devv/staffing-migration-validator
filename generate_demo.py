"""Generate the three fictional staffing exports used in the walkthrough."""

import csv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def write_table(folder, entity, header, rows):
    with (folder / f"{entity}.csv").open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(header)
        writer.writerows(rows)


def generate(root=ROOT / "data"):
    for scenario in ("legacy", "target_initial", "target_corrected"):
        folder = root / scenario
        folder.mkdir(parents=True, exist_ok=True)
        legacy = scenario == "legacy"
        branches = ("IND-01", "AKR-02") if legacy else ("IND", "AKR")
        write_table(folder, "candidates", ["id", "branch", "status"], [
            (f"C-{i:04}", branches[i > 60], "Available" if legacy else "Ready")
            for i in range(1, 101)
        ])
        write_table(folder, "job_orders", ["id", "branch", "status"], [
            (f"J-{i:03}", branches[i > 6], "Unfilled" if legacy else "Open")
            for i in range(1, 11)
        ])
        write_table(folder, "placements",
                    ["id", "branch", "status", "candidate_id", "job_order_id"], [
            (f"P-{i:04}", branches[i > 60 or
                 (i == 42 and scenario == "target_initial")],
             "Working" if legacy else "Active", f"C-{i:04}", f"J-{(i - 1) // 10 + 1:03}")
            for i in range(1, 101)
        ])


if __name__ == "__main__":
    generate()
