# Operator schedule evidence — 2026-12-12

Source: https://www.cootranur.com/rutas-y-horarios (retrieved 2026-12-12; schedule effective date not stated).

Cootranur publishes main first/last dispatches on six routes (15 day-type windows) and 20 explicitly listed weekday early departures under Media Vuelta. The accompanying stop lists distinguish outbound and return. The three complementary routes C01, C07 and C13 do not list Sunday windows; absence is not a cancellation notice. Published early dispatch intervals are E01 10 min, E05 10 min, C01 14 min, C07 11 min, C13 10 min, C15 7 min. These are intervals between the particular listed departures, not verified all-day headways. See the two dated CSVs.

This source changes the research interpretation: the MV marker in RUTI is consistent with Media Vuelta, i.e. a partial trip, not evidence that the vehicle is out of service. Do not blanket-exclude marked patterns from the eventual feed. Match the operator terminal, ordered stops, day and timing to individual pattern IDs; distinguish morning positioning service, evening short-turns and other variants. No schedule is yet assigned to an MV pattern by this change. Operator main departures take priority only when the corresponding origin and pattern are verified. Preserve conflicting RUTI windows separately, and do not infer Sunday from a missing operator entry.

Official municipal 2022–2023 plan gives system-wide historical headways of 3.5–20 minutes, not route-specific current values. No default all-day headway has been assigned.

Geometry milestone: run https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48984441005 assembled 46 unmarked patterns (42 checked, 4 review, 0 blocked). C16-A/B directional detours and C2/C12-A independently reconstructed corridors remain review candidates. The 41 marked patterns are a separate geometry/service research queue; 46 is not the final passenger-pattern count.

## Direction audit — run #12 (12 December 2026)

E01 pattern 1000000380 is the only marked Udenar–Dolores partial itinerary, from source stop 1265 to 4370. RUTI weekday window 06:10–06:30; Cootranur lists 06:05, 06:15 and 06:25 from Udenar. The last two already map uniquely. Add the first as a pinned operator-based candidate, with a five-minute source-window conflict recorded, only if the stop IDs, exact partial path and source window still agree with the audit. This is a narrow operator-priority interpretation, not a generic tolerance rule. It still requires CI verification and does not establish an independently confirmed current timetable.

E01 1000000382 begins at Dolores but ends at Via la Laguna, not Dolores or Udenar. Do not copy the other regular route's timetable onto it without evidence. E05 has an early-time conflict and an ambiguous operator terminal label (Udenar–Briceño); leave the additional departure unmapped. C01 and C07 early published origins conflict with the RUTI morning MV direction; C13 has an origin-label/corridor mismatch. Keep these unmatched rather than reverse a pattern or invent its departure terminal. E06 1000000310 still lacks a source window.

C12-B patterns 1000000393 and 1000000395 retain their historical shapes: all six local road probes introduced excessive detours, and run #12 found no acceptable alternative measured terminal projection. Four canonical stop-order warnings remain at stops 1025/1020; no coordinates or sequence changed. Review in the editor rather than forcing a geometry or fabricating chainage.
