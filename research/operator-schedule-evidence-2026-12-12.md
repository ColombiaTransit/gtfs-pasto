# Operator schedule evidence — 2026-12-12

Source: https://www.cootranur.com/rutas-y-horarios (retrieved 2026-12-12; schedule effective date not stated).

Cootranur publishes main first/last dispatches on six routes (15 day-type windows) and 20 explicitly listed weekday early departures under Media Vuelta. The accompanying stop lists distinguish outbound and return. The three complementary routes C01, C07 and C13 do not list Sunday windows; absence is not a cancellation notice. Published early dispatch intervals are E01 10 min, E05 10 min, C01 14 min, C07 11 min, C13 10 min, C15 7 min. These are intervals between the particular listed departures, not verified all-day headways. See the two dated CSVs.

This source changes the research interpretation: the MV marker in RUTI is consistent with Media Vuelta, i.e. a partial trip, not evidence that the vehicle is out of service. Do not blanket-exclude marked patterns from the eventual feed. Match the operator terminal, ordered stops, day and timing to individual pattern IDs; distinguish morning positioning service, evening short-turns and other variants. No schedule is yet assigned to an MV pattern by this change. Operator main departures take priority only when the corresponding origin and pattern are verified. Preserve conflicting RUTI windows separately, and do not infer Sunday from a missing operator entry.

Official municipal 2022–2023 plan gives system-wide historical headways of 3.5–20 minutes, not route-specific current values. No default all-day headway has been assigned.

Geometry milestone: run https://github.com/ColombiaTransit/gtfs-pasto/actions/runs/48984441005 assembled 46 unmarked patterns (42 checked, 4 review, 0 blocked). C16-A/B directional detours and C2/C12-A independently reconstructed corridors remain review candidates. The 41 marked patterns are a separate geometry/service research queue; 46 is not the final passenger-pattern count.
