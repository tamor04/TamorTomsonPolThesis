# CBI/EDOC 2026 experiment artifact

This directory contains the existing data used for the 340-trial evaluation of
the physical decentralized Proof-of-Location prototype.

The source files were supplied by the project authors for the CBI/EDOC 2026
camera-ready artifact. `data/SHA256SUMS` records their download-time integrity
hashes. Unless otherwise stated, this directory is distributed under the
repository's GPLv3 license.

## Contents

- `data/ProofOfLocationExperiments.xlsx`: original source workbook.
- `data/trials.csv`: normalized trial-level data extracted from the workbook.
- `data/prototype_outputs/`: deployment and prototype-output snapshots supplied
  with the workbook. These files provide implementation context and are not used
  to calculate the trial statistics.
- `scripts/extract_workbook.py`: standard-library XLSX-to-CSV extractor.
- `scripts/analyze_trials.py`: standard-library validation and statistics script.
- `analysis_summary.md`: generated descriptive statistics and Wilson intervals.

## Scenario mapping

The workbook and paper use slightly different labels:

| Workbook label | Normalized scenario | Paper phase |
|---|---|---|
| Phase 1, Locations 1--4 | `nominal` | Phase 1 nominal |
| Phase 1, Location 5 | `out_of_zone` | Phase 1 control |
| Phase 2 | `mobility` | Phase 2 mobility stress |
| Phase 3A | `malicious_range` | Phase 3 range inflation |
| Phase 3B | `stale_replay` | Phase 4 stale replay |

Each interior scenario contains 20 trials at each of four locations. The
out-of-zone control contains 20 trials, for 340 attempts in total.

The normalized name `stale_replay` preserves the campaign's original label.
Operationally, these trials injected a ten-block-old reference at one witness
bridge and measured its rejection before ledger submission; they did not replay
a captured UWB transcript. The released firmware subsequently completed the
prover-return binding documented in the repository root.

During Phase 2, the workbook uses `position_error_p2_moved` for trials measured
relative to the post-move position and the literal marker `MOVING` for transition
records. The normalized CSV preserves both the original error column and this
additional field; the analysis reports stationary, transition, and moved segments
separately.

## Reproduction

From the repository root:

```bash
python3 experiments/scripts/extract_workbook.py
python3 experiments/scripts/analyze_trials.py
```

Both scripts use only Python's standard library. The analysis checks the expected
scenario counts, total trial count, and uniqueness of trial identifiers before
producing the summary. SD denotes sample standard deviation. P95 uses the
empirical nearest-rank definition.

The 0.5 m RMS threshold analysis is explicitly post-hoc: the same campaign was
used to select and evaluate that candidate threshold.

The public offline verifier uses this same 0.5 m candidate for consistency with
the reported post-hoc analysis. It should be recalibrated and validated on
held-out benign and adversarial data before deployment.
