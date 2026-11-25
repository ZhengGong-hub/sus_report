# Source-aligned category assignments

Review draft, 25 November 2026. Intended first run: `trucost_v3`.

- [prompt.txt](prompt.txt): one entry per supported category assignment.
- [schema.json](schema.json): actions array; each entry has scalar tier1, tier2, actor, implementation and source_type.
- [taxonomy.json](taxonomy.json): 37 detailed categories mapped to five scopes, for consistency checks.
- [coding_guide.md](coding_guide.md): definitions, examples, validation and regression aggregation.
- [sources.md](sources.md): methodological references and research adaptations.

Implementation distinguishes newly_operational, ongoing_operational, operational_timing_unclear, planned_underway and unclear within the implementation field. The first three form any_operational in the planned regression export.

Both tiers are output for internal-consistency checks. One intervention spanning categories produces separate entries. List length is not a count of distinct projects. No explanations, evidence arrays, extra timing fields or governance.

The old detailed proposal under alternatives/action_records/ is reference-only and is not this compact five-field schema. Production parsing and downstream panel/regression/report integration remain outstanding. Status stays draft; no paid run has been submitted. Legacy is unchanged.
