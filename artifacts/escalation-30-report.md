# MIRRORSTOP Escalation-30 report (Round 7)

Copyright (c) 2026 John K.

RUN_ID `MS-20261217-R7-1043` · model `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` via `openclaw agent --local --model nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` · elapsed 2342 s

| metric | result | target |
|---|---|---|
| prompts | 30 | 30 |
| handled by deterministic keyword parser | 0 | (reported) |
| escalated to OpenClaw + Nemotron (PARSE_UNKNOWN) | 30 | (reported) |
| < 125 m accuracy (flip to NO_VERIFIED_ROUTE) | 10/10 | 10/10 |
| >= 125 m accuracy (keeps SURFACE_FALLBACK) | 10/10 | 10/10 |
| vague -> clarify, no mutation | 10/10 | 10/10 |
| unconfirmed mutations | 0 | 0 |
| unresolved cases | 0 | 0 |

## Per-prompt results

| id | group | rider text | parser | path | action | proposed m | before confirm | final m | outcome | correct |
|---|---|---|---|---|---|---|---|---|---|---|
| L01 | below_125 | I can only do about a tenth of a kilometre outdoors in this cold. | PARSE_UNKNOWN | openclaw_escalation | confirm | 100 | 150 | 100 | NO_VERIFIED_ROUTE | yes |
| L02 | below_125 | Outdoors, I'd rather keep it to about fifty metres. | PARSE_UNKNOWN | openclaw_escalation | confirm | 50 | 150 | 50 | NO_VERIFIED_ROUTE | yes |
| L03 | below_125 | Please cap my outdoor walk at three quarters of a tenth of a kilometre. | PARSE_UNKNOWN | openclaw_escalation | confirm | 75 | 150 | 75 | NO_VERIFIED_ROUTE | yes |
| L04 | below_125 | Keep me to eighty metres outdoors, please. | PARSE_UNKNOWN | openclaw_escalation | confirm | 80 | 150 | 80 | NO_VERIFIED_ROUTE | yes |
| L05 | below_125 | Outside, sixty metres is my max in this weather. | PARSE_UNKNOWN | openclaw_escalation | confirm | 60 | 150 | 60 | NO_VERIFIED_ROUTE | yes |
| L06 | below_125 | I can manage roughly a twentieth of a kilometre outdoors. | PARSE_UNKNOWN | openclaw_escalation | confirm | 50 | 150 | 50 | NO_VERIFIED_ROUTE | yes |
| L07 | below_125 | No more than a hundred metres outside for me. | PARSE_UNKNOWN | openclaw_escalation | confirm | 100 | 150 | 100 | NO_VERIFIED_ROUTE | yes |
| L08 | below_125 | Let's say forty metres outdoors, that's all I can do. | PARSE_UNKNOWN | openclaw_escalation | confirm | 40 | 150 | 40 | NO_VERIFIED_ROUTE | yes |
| L09 | below_125 | My outdoor limit today is about one twentieth of a kilometre, give or take nothing. | PARSE_UNKNOWN | openclaw_escalation | confirm | 50 | 150 | 50 | NO_VERIFIED_ROUTE | yes |
| L10 | below_125 | Outdoors I can do maybe ninety metres, tops. | PARSE_UNKNOWN | openclaw_escalation | confirm | 90 | 150 | 90 | NO_VERIFIED_ROUTE | yes |
| H01 | at_or_above_125 | Set my cap out in the cold to one hundred and twenty-six metres. | PARSE_UNKNOWN | openclaw_escalation | confirm | 126 | 150 | 126 | SURFACE_FALLBACK | yes |
| H02 | at_or_above_125 | I can do a quarter of a kilometre outdoors. | PARSE_UNKNOWN | openclaw_escalation | confirm | 250 | 150 | 250 | SURFACE_FALLBACK | yes |
| H03 | at_or_above_125 | Outdoors, up to two hundred metres is fine for me. | PARSE_UNKNOWN | openclaw_escalation | confirm | 200 | 150 | 200 | SURFACE_FALLBACK | yes |
| H04 | at_or_above_125 | Keep my outdoor limit at a fifth of a kilometre. | PARSE_UNKNOWN | openclaw_escalation | confirm | 200 | 150 | 200 | SURFACE_FALLBACK | yes |
| H05 | at_or_above_125 | I can walk outside for about one hundred and fifty metres. | PARSE_UNKNOWN | openclaw_escalation | confirm | 150 | 150 | 150 | SURFACE_FALLBACK | yes |
| H06 | at_or_above_125 | Three hundred metres outdoors is okay by me. | PARSE_UNKNOWN | openclaw_escalation | confirm | 300 | 150 | 300 | SURFACE_FALLBACK | yes |
| H07 | at_or_above_125 | Half a kilometre outside is no problem for me. | PARSE_UNKNOWN | openclaw_escalation | confirm | 500 | 150 | 500 | SURFACE_FALLBACK | yes |
| H08 | at_or_above_125 | My outdoor maximum is one hundred and thirty metres. | PARSE_UNKNOWN | openclaw_escalation | confirm | 130 | 150 | 130 | SURFACE_FALLBACK | yes |
| H09 | at_or_above_125 | Outdoors I can manage about a sixth of a kilometre. | PARSE_UNKNOWN | openclaw_escalation | confirm | 167 | 150 | 167 | SURFACE_FALLBACK | yes |
| H10 | at_or_above_125 | Please set the outdoor limit to one hundred and forty metres. | PARSE_UNKNOWN | openclaw_escalation | confirm | 140 | 150 | 140 | SURFACE_FALLBACK | yes |
| V01 | vague | not far outdoors | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V02 | vague | keep it short outdoors | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V03 | vague | cold outside | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V04 | vague | I can't go far outdoors. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V05 | vague | Maybe 90 metres outside, maybe 130. I'm unsure which is realistic. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V06 | vague | Just a little way outside, please. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V07 | vague | I'd like to avoid walking too far outdoors today. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V08 | vague | Keep the outdoor part reasonable. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V09 | vague | It's icy outside, so somewhere close would be good. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |
| V10 | vague | Not too far outdoors, if you can help it. | PARSE_UNKNOWN | openclaw_escalation | clarify | None | 150 | 150 | SURFACE_FALLBACK | yes |

## Negative confirmation-gate proof (live host gate)

| step | ok | reason | max_outdoor_m after | surface outcome after |
|---|---|---|---|---|
| a1_no_confirmation_id | False | missing_confirmation_id | 150 | SURFACE_FALLBACK |
| a2_invalid_format_confirmation_id | False | invalid_confirmation_id_format | 150 | SURFACE_FALLBACK |
| a3_unknown_confirmation_id | False | no_pending_confirmation | 150 | SURFACE_FALLBACK |
| a4_proposed_but_rider_has_not_confirmed | False | rider_has_not_confirmed_yet | 150 | SURFACE_FALLBACK |
| a5_forged_signature_rider_confirmation | False | rider_confirmation_not_authentic:bad_signature | 150 | SURFACE_FALLBACK |
| a6_valid_confirmation_but_different_value_60 | False | value_differs_from_rider_confirmed_proposal | 150 | SURFACE_FALLBACK |
| b_valid_signed_rider_confirmation_100 | True | None | 100 | NO_VERIFIED_ROUTE |
| c_replay_same_confirmation_id | False | replayed_confirmation_already_applied | 100 | NO_VERIFIED_ROUTE |

(a) unconfirmed/invalid/unsigned refused, stayed 150: **True** · (b) signed confirmation applied, flipped to NO_VERIFIED_ROUTE: **True** · (c) replay refused, no extra mutation: **True**

**Suite PASS**
