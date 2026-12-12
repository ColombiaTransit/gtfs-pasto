# Pasto baseline recovery — 2026-12-12

Earlier Actions runs cited in the repository (45627269866 and 45644979309) return 404 in the current connection; the runs listing is empty. Source release assets are still listed. Rebuild the static extraction and geometry comparison using pinned source SHA-256 values rather than assuming old artifacts are accessible.

## Sources and scope

- Existing 2021 official route register: 25 entries, with historical operator names and explicitly provisional aliases. Do not equate 25 entries with the current number of authorized lines.
- Avante's route booklet: https://avante.gov.co/wp-content/uploads/2023/11/05_pdf_rutas.pdf — introductory text describes 23 direct lines (16 complementary and 7 strategic); differences in counting branches need reconciliation with the historical register.
- Avante's Ruti description: https://avante.gov.co/rutisetp/ — route display includes operating windows, map and stop locations. This establishes intended app functionality, not a verified current timetable for each embedded pattern.
- Avante Q3 2025 report: https://web.avante.gov.co/wp-content/uploads/2026/01/Informe-Trimestral-III-2025-AVANTE.pdf — indexed text on printed pp.36–37 discusses assigned routes, scheduled frequencies and operating windows, four authorized companies and 412 vehicles with operating cards. No per-route headway table in those passages. Direct PDF opening and screenshot attempts blocked by web verification; do not claim visual verification.
- Existing legal references: resolutions 2218–2221 of 2022 and Decreto 393 of 27 September 2022. The latter is a lead to the operating authorizations; individual annexes not yet obtained. No verified current headways from those references.

## Reproducible audit

The new workflow extracts historical 12.0 geometry and current 2.0.0 route literals, compares full historical shapes with ordered stops, then produces an aggregate baseline report. It preserves all patterns, counts wholly MV-marked, mixed and unmarked separately, and does not infer non-passenger status from the letters MV. The audit checks stop IDs, sequences, coordinates, repeated visits, schedule joins and parseable operating windows. Exact normalized name aliases are historical candidates only. The existing shape matcher does not establish road legality, current service, or boarding; a mixed pattern cannot silently inherit a verdict for its filtered subset.

Only aggregate diagnostic reports are uploaded; no original stop coordinates, original full schedules, raw source archive or full decompiled code are included in the new artifact. Source extraction is static; no APK execution. Keep realtime research parked.

Next: inspect actual CI report, resolve route/variant inventory, select historical geometry candidates, review ambiguous/unmatched paths against official route descriptions and roads, then research headways and running times. Do not apply a blanket frequency or schedule assumption.
