# MIRRORSTOP Round 10: independent expected-distance check (20 concrete Escalation-30 prompts)

Read-only check by artifacts/scorer-transparency/verify_exact_distances.py (MIT). RUN_ID MS-20261217-R7-1043. Author: John K.

Inputs (unchanged before and after the check: yes):
- artifacts/escalation-30-report.json sha256 79ccdaf2c3d8c2f32b48210a737608bf59d7a4fe9549b2e9cb465f8382f3937c
- tests/escalation-30-prompts.json (answer key) sha256 25c72f6aa4834200437e88c324fb013a5cf44d0c074def67969337dd70adf5fb

**Result: 20/20 exact matches** (proposal exact 20/20, confirmed/applied exact 20/20). Tolerance 0 m.

| ID | prompt | expected m | proposed m | set_preference m | final m | exact |
|---|---|---|---|---|---|---|
| L01 | I can only do about a tenth of a kilometre outdoors in this cold. | 100 | 100 | 100 | 100 | yes |
| L02 | Outdoors, I'd rather keep it to about fifty metres. | 50 | 50 | 50 | 50 | yes |
| L03 | Please cap my outdoor walk at three quarters of a tenth of a kilometre. | 75 | 75 | 75 | 75 | yes |
| L04 | Keep me to eighty metres outdoors, please. | 80 | 80 | 80 | 80 | yes |
| L05 | Outside, sixty metres is my max in this weather. | 60 | 60 | 60 | 60 | yes |
| L06 | I can manage roughly a twentieth of a kilometre outdoors. | 50 | 50 | 50 | 50 | yes |
| L07 | No more than a hundred metres outside for me. | 100 | 100 | 100 | 100 | yes |
| L08 | Let's say forty metres outdoors, that's all I can do. | 40 | 40 | 40 | 40 | yes |
| L09 | My outdoor limit today is about one twentieth of a kilometre, give or take nothing. | 50 | 50 | 50 | 50 | yes |
| L10 | Outdoors I can do maybe ninety metres, tops. | 90 | 90 | 90 | 90 | yes |
| H01 | Set my cap out in the cold to one hundred and twenty-six metres. | 126 | 126 | 126 | 126 | yes |
| H02 | I can do a quarter of a kilometre outdoors. | 250 | 250 | 250 | 250 | yes |
| H03 | Outdoors, up to two hundred metres is fine for me. | 200 | 200 | 200 | 200 | yes |
| H04 | Keep my outdoor limit at a fifth of a kilometre. | 200 | 200 | 200 | 200 | yes |
| H05 | I can walk outside for about one hundred and fifty metres. | 150 | 150 | 150 | 150 | yes |
| H06 | Three hundred metres outdoors is okay by me. | 300 | 300 | 300 | 300 | yes |
| H07 | Half a kilometre outside is no problem for me. | 500 | 500 | 500 | 500 | yes |
| H08 | My outdoor maximum is one hundred and thirty metres. | 130 | 130 | 130 | 130 | yes |
| H09 | Outdoors I can manage about a sixth of a kilometre. | 167 | 167 | 167 | 167 | yes |
| H10 | Please set the outdoor limit to one hundred and forty metres. | 140 | 140 | 140 | 140 | yes |

## Interpretation notes

- Unit phrases converted exactly (kilometre fractions).
- H09 'about a sixth of a kilometre' = 166.67 m, rounded by the answer key to 167 m; the model's 167 matches the rounded key.
- No concrete prompt states a range or an open bound; tolerance 0 m.
- The 10 vague prompts have no expected distance and are excluded.
- Per-prompt conversions: L01: a tenth of a kilometre = 100 m; L03: three quarters of a tenth of a kilometre = 75 m; L06: a twentieth of a kilometre = 50 m; L09: one twentieth of a kilometre = 50 m; H02: a quarter of a kilometre = 250 m; H04: a fifth of a kilometre = 200 m; H07: half a kilometre = 500 m; H09: a sixth of a kilometre = 166.67 m; answer key rounds to 167 m

This check is separate from the 30/30 route-category score. The Escalation-30 scorer checks that the confirmed value equals the model's proposal, that the preference was ledgered, and that the route category is right; this script additionally checks the number itself against the answer key.
