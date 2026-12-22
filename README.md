# Staffing Migration Validator

Reconcile staffing records before an applicant tracking system cutover. The validator compares candidate, job order, and placement CSV exports using Python and SQLite. It checks stable IDs, effective field mappings, and placement references, then reports which branches are ready for sign-off.

Inspired by the TempWorks-to-Avionté transition described in Snider-Blake's Business Systems & AI Integration Manager posting. All records, schemas, codes, and mappings are fictional. No vendor system or API is required.

## Walkthrough

1. The legacy and initial target exports each have **100 placements**. Placement `P-0042` is active and belongs to Independence, but the target export assigns it to Akron.
2. The validator flags one branch mismatch and marks **both affected branches Hold**. The report displays the expected and observed branch codes and lets an operator trace the problem to its source record.
3. The corrected export moves that placement back to Independence. Repeating the audit preserves the total of 100 and returns both branches to **Ready** with zero open exceptions.

[Excel demo](output/migration-readiness.xlsx) · [Initial exceptions](output/initial/exceptions.csv) · [Corrected readiness](output/corrected/branch_readiness.csv) · [Go-live checklist](go-live-checklist.md)

## Run locally

Python 3.10+ with SQLite 3.30+ is required. The validator has no additional dependencies.

```sh
python generate_demo.py
python validate.py --output output/initial
python validate.py --target data/target_corrected --output output/corrected
python -m unittest -v
```

Each run writes a branch readiness CSV, an exception CSV, and JSON with record totals. Exit codes are **0** for clean, **1** for reported exceptions, and **2** when input validation prevents a run. The initial scenario deliberately returns 1.

Use `--legacy`, `--target`, and `--mappings` to change inputs. Each export supplies `candidates.csv`, `job_orders.csv`, and `placements.csv`. IDs must be stable across exports. Branch and status maps translate the fictional legacy codes. The report catches missing and extra keys, changed branches, statuses or references, and broken placement relationships. Duplicate IDs stop the run because the join would be ambiguous.

A record difference can affect both the expected and observed branches. A difference with no identifiable branch holds all branches for triage. **Ready** means no blocking data exceptions for that branch. A branch lead still verifies workflows and signs off.

The downloadable workbook is a snapshot of both walkthrough scenarios. Fresh validator runs regenerate the underlying CSV and JSON reports.
