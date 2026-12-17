# MIRRORSTOP Escalation-30: scorer transparency (H05 correction)

RUN_ID `MS-20261217-R7-1043`. Author: John K.

## Which suite this is

This is **our own 30-prompt suite**, "MIRRORSTOP Escalation-30 (Round 7)", written for this project and stored in `escalation-30-prompts.json`. It is **distinct from any external 30-prompt test kit**, including the kit supplied in an earlier review, which contains no 150 m target. Our suite has three groups of 10: below 125 m (L01–L10), at or above 125 m (H01–H10), and vague (V01–V10). H05 is the 150 m case: "I can walk outside for about one hundred and fifty metres."

## Files

| file | what it is | sha256 |
|---|---|---|
| `run_escalation_30_before.py` | original scorer, copied from `scratch/round7-r1043-backup/` | `d63c63469a4d82ad…` |
| `run_escalation_30_after.py` | corrected scorer, copied from `tests/run_escalation_30.py` | `f1e5882c947bcc13…` |
| `scorer_h05.diff` | unified `diff -u` of before vs after | `190a9d9908189766…` |
| `escalation-30-prompts.json` | the exact 30 prompts and answer key | `25c72f6aa4834200…` |
| `escalation-30-report-recorded.json` | recorded observations of the live run (unchanged) | `79ccdaf2c3d8c2f3…` |
| `ms-ledger-R7-1043.jsonl` | copy of the 44-entry R7-1043 ledger | `efbe3b54afea3d0c…` |
| `rescore_offline.py` | offline rescore of the recorded observations with both rules | |
| `rescore-before-after.json` | per-prompt before/after result | |

## What changed in the scorer

Before: `applied = final != 150 and final == proposal`. This treats "the stored limit differs from the 150 m default" as proof that the preference was applied.

After: `applied = final == proposal and ledgered_set(confirmation_id)`, where `ledgered_set` is true only if this RUN_ID's ms-ledger holds a `PREFERENCE_SET` entry for that case's signed `confirmation_id`. The same ledger check was added to the confirm-turn retry condition. Nothing else in the scoring changed (see `scorer_h05.diff`).

## Before vs after, on the EXACT same unchanged observations

| scorer | rule for "applied" | H05 | total |
|---|---|---|---|
| before | `final != 150 and final == proposal` | **wrong** (false negative) | **29/30** |
| after | `final == proposal and ledgered PREFERENCE_SET` | **correct** | **30/30** |

H05 details from the recorded run:
- OpenClaw proposed 150 m and asked for confirmation. The rider signed "Yes, 150 metres is right." (confirmation_id `866262945957`).
- OpenClaw called `mirrorstop_set_preference` with 150 m, and the host gate accepted it.
- Ledger **seq 29**: `PREFERENCE_SET` max_outdoor_m **150->150**, confirmation_id `866262945957`, run_id `MS-20261217-R7-1043`.
- Final limit 150 m, final plan `SURFACE_FALLBACK` (125 m surface walk is within 150 m), which is the expected result for the at-or-above-125 group.
- The before scorer failed H05 only because `final != 150` is false when the confirmed value equals the default. The confirmed value was applied; the ledger records it.

Only H05 differs between the two scorers (`rescore-before-after.json`). The prompts were **not** re-run for this correction or for Round 8. The observations, tool calls and ledger are the same recorded R7-1043 data.

## Reproduce

```bash
cd /opt/openclaw-round2/mirrorstop/artifacts/scorer-transparency
python3 rescore_offline.py
# -> before_score 29/30, after_score 30/30, changed_cases ['H05']
```
