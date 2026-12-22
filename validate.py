"""Reconcile fictional staffing export schemas and produce a branch go-live report."""

import argparse
import csv
import json
from pathlib import Path
import sqlite3

ROOT = Path(__file__).resolve().parent
BASE_FIELDS = ("id", "branch", "status")
REFERENCE_FIELDS = ("candidate_id", "job_order_id")
ENTITIES = ("candidates", "job_orders", "placements")
ISSUE_FIELDS = ("entity", "id", "code", "expected_branch", "target_branch",
                "expected_value", "observed_value")


def read_csv(path, fields):
    with path.open(newline="", encoding="utf-8-sig") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != list(fields):
            raise ValueError(f"{path.name}: expected columns {', '.join(fields)}")
        for line_number, row in enumerate(reader, 2):
            if None in row or any(value is None or not value.strip() for value in row.values()):
                raise ValueError(f"{path.name}:{line_number}: missing or extra field")
            yield tuple(row[field].strip() for field in fields)


def load_exports(database, folder, side):
    for entity in ENTITIES:
        fields = BASE_FIELDS + REFERENCE_FIELDS if entity == "placements" else BASE_FIELDS
        for row in read_csv(folder / f"{entity}.csv", fields):
            details = row if entity == "placements" else (*row, None, None)
            try:
                database.execute("insert into records values (?,?,?,?,?,?,?)", (side, entity, *details))
            except sqlite3.IntegrityError as error:
                raise ValueError(f"{side}/{entity}.csv: duplicate ID {row[0]}") from error


def reconcile(legacy, target, mappings=ROOT / "data"):
    with sqlite3.connect(":memory:") as db:
        db.row_factory = sqlite3.Row
        db.executescript("""
            create table records (
                side text, entity text, id text, branch text, status text,
                candidate_id text, job_order_id text, primary key (side, entity, id)
            );
            create table branch_map (
                legacy_branch text primary key, target_branch text unique, branch_name text not null
            );
            create table status_map (
                entity text, legacy_status text, target_status text, primary key (entity, legacy_status)
            );
        """)
        db.executemany("insert into branch_map values (?,?,?)",
                       read_csv(mappings / "branch_map.csv",
                                ("legacy_branch", "target_branch", "branch_name")))
        db.executemany("insert into status_map values (?,?,?)",
                       read_csv(mappings / "status_map.csv",
                                ("entity", "legacy_status", "target_status")))
        load_exports(db, legacy, "legacy")
        load_exports(db, target, "target")
        db.executescript((ROOT / "validate.sql").read_text())
        issues = [dict(row) for row in db.execute(
            "select * from exceptions order by entity, id, code"
        )]
        controls = [dict(row) for row in db.execute("""
            with entities(entity) as (values ('candidates'), ('job_orders'), ('placements'))
            select e.entity,
                   count(r.id) filter (where r.side = 'legacy') as legacy_rows,
                   count(r.id) filter (where r.side = 'target') as target_rows
            from entities e left join records r using (entity)
            group by e.entity order by e.entity
        """)]
        branches = [dict(row) for row in db.execute("""
            select b.target_branch as branch, b.branch_name,
                   (select count(*) from expected
                    where entity = 'placements' and expected_branch = b.target_branch)
                   as legacy_placements,
                   (select count(*) from target
                    where entity = 'placements' and branch = b.target_branch)
                   as target_placements
            from branch_map b order by b.branch_name
        """)]

    known = {branch["branch"] for branch in branches}
    if not known:
        raise ValueError("At least one branch mapping is required")
    if not any(row["legacy_rows"] for row in controls):
        raise ValueError("Legacy export has no records")
    unrouted = 0
    for issue in issues:
        impacted = {issue["expected_branch"], issue["target_branch"]} & known
        if not impacted:
            unrouted += 1
        issue["affected_branches"] = ", ".join(sorted(impacted)) or "All branches"

    for branch in branches:
        branch["exceptions"] = sum(
            branch["branch"] in (issue["expected_branch"], issue["target_branch"])
            for issue in issues
        ) + unrouted
        branch["decision"] = "Hold" if branch["exceptions"] else "Ready"
    return {"controls": controls, "branches": branches, "issues": issues}


def write_csv(path, fields, rows):
    with path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.DictWriter(file, fieldnames=fields, lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--legacy", type=Path, default=ROOT / "data/legacy")
    parser.add_argument("--target", type=Path, default=ROOT / "data/target_initial")
    parser.add_argument("--mappings", type=Path, default=ROOT / "data")
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    try:
        report = reconcile(args.legacy, args.target, args.mappings)
    except (OSError, ValueError, sqlite3.Error) as error:
        parser.exit(2, f"Validation could not run: {error}\n")
    args.output.mkdir(parents=True, exist_ok=True)
    write_csv(args.output / "exceptions.csv", (*ISSUE_FIELDS, "affected_branches"), report["issues"])
    write_csv(args.output / "branch_readiness.csv", list(report["branches"][0]), report["branches"])
    (args.output / "report.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    for row in report["branches"]:
        print(f"{row['branch_name']}: {row['decision']} ({row['exceptions']} exceptions)")
    return int(bool(report["issues"]))


if __name__ == "__main__":
    raise SystemExit(main())
