# Source-aligned category assignments

Review draft, 25 November 2026. Definition ID `source_aligned`; intended first run `trucost_v3`. Supersedes the chunk-level boolean proposal. Legacy remains unchanged.

## Exact output contract

The root has one field, `actions`, an array. Each item contains exactly five scalar strings:

| Field | Allowed values |
|---|---|
| tier1 | S1, S2, S3U, S3D, CDR |
| tier2 | One of the 37 category IDs in taxonomy.json |
| actor | own_operations, other_parties, unclear |
| implementation | newly_operational, ongoing_operational, operational_timing_unclear, planned_underway, unclear |
| source_type | stationary_combustion, mobile_combustion, process_emissions, fugitive_emissions, purchased_energy, other, unclear |

One entry represents one supported category assignment to an intervention, not necessarily a distinct project. If one intervention supports two categories, output two entries. If two interventions in one category have different implementation/actor/source values, keep both. Collapse identical five-field entries. No arrays inside entries, mixed values, booleans, explanations, quotations, separate timing/activity-type fields or governance.

Both Tier-1 and Tier-2 are elicited. Their agreement provides an internal-consistency diagnostic, not proof that the text supports the classification. The original excerpt is retained externally for substantive review.

## Inclusion and dimensions

A category assignment requires a concrete mitigation action, whether operational, planned/underway, or with unclear implementation. A percentage target, emissions outcome or inventory listing alone is not an action. No realized or quantified reduction is required. Unknown source/category assignments are omitted rather than forced into other_*; an empty list means no supported categorizable action was found, not no action in reality.

Implementation has five mutually exclusive values per entry:

- **newly_operational:** explicitly began operation or completed the operational change during the reporting period. First mention is not evidence of new adoption.
- **ongoing_operational:** explicit current operation carried over from an earlier period. Both prior implementation and continuation must be supported.
- **operational_timing_unclear:** operation/current implementation is clear, but its start relative to the reporting period is not. Present-tense operation alone belongs here. Do not classify it as ongoing merely because it is operating.
- **planned_underway:** proposed/approved/scheduled or under construction/installation without evidence of operation.
- **unclear:** whether the intervention is currently operating/implemented is unknown. This differs from uncertainty only about its start date.

A functioning pilot uses the appropriate operational value. An isolated historical installation date does not establish continued operation. Explicitly ceased/historical-only measures without present relevance are excluded. An operating phase and separately planned expansion receive separate entries. Do not invent a report period from publication date or an isolated date in the excerpt; use operational_timing_unclear when operation is supported but period linkage is not.

Examples: “commissioned this year” supports newly_operational; “we continue operating the boiler commissioned in a previous reporting period” supports ongoing_operational; “we operate an efficient boiler” supports operational_timing_unclear; “we installed a boiler in 2010” alone does not establish current use and cannot justify ongoing_operational.


Actor identifies whose activity/emissions are affected, not who announces or funds the intervention. Own operations means within the company's own inventory boundary; other_parties covers external suppliers/customers and other value-chain parties. Respect lease/control accounting context. Unclear is allowed only when the category remains supported despite actor ambiguity; if the uncertainty prevents determining the required scope, omit that assignment.

Every entry's five fields must describe the same underlying intervention/effect. Split independently supported categories/effects into separate entries rather than mix actors or statuses from unrelated passages. The model receives chunk text as before; no report-context wrapper or external emissions outcomes are assumed.

## Source type

`source_type` describes the emissions source addressed by this assignment; `tier2` describes the intervention mechanism. It does not add a new scope. The four physical-source families follow the GHG Protocol source distinctions referenced in sources.md. Adding purchased_energy, other and unclear and applying this cross-classification to actions are our research coding choices.

- stationary_combustion: fuel burned in fixed equipment, e.g. boilers/furnaces.
- mobile_combustion: fuel burned in vehicles/mobile equipment.
- process_emissions: non-combustion physical/chemical processes.
- fugitive_emissions: leaks, venting or releases, e.g. methane/refrigerants.
- purchased_energy: acquired electricity/heat/steam/cooling is the addressed energy source; do not recode it as the power supplier's combustion.
- other: a positively identified source/phenomenon outside these types, including atmospheric removal or offset activity. Not a synonym for missing information.
- unclear: the action/category is supported but source type cannot be established. Preserve the entry; do not infer a subtype from a broad category or company sector.

Use the source targeted or displaced, not the replacement technology. Electric replacement of a diesel truck targets mobile_combustion; replacement of a gas boiler targets stationary_combustion. Purchased-electricity efficiency targets purchased_energy. Customer diesel-vehicle efficiency can be S3D with mobile_combustion and other_parties: physical source type does not imply company-own S1. Cross-scope purchased_energy assignments require evidence of whose purchased energy is affected.

One intervention addressing distinct supported source types produces separate entries, even when tier2 is identical. Do not add project counts, deployment extent or an implementation-year field. For unresolved combinations, keep unclear rather than guess. Source type unknown is not evidence of no action.

## Changes addressing legacy issues

- Separate direct-fuel efficiency from purchased-energy efficiency.
- Classify onsite renewables by displaced energy, not simply ownership/location.
- Explicitly identify electrification of own combustion sources; do not treat extra purchased-electricity use as a mitigation action.
- Preserve planned/uncertain implementation instead of silently treating it as absence.
- Keep reporting-company versus other-party effects linked to each category assignment.
- Retain both scope/category labels for checking their consistency; broad regression flags are subsequently aggregated from validated entries.
- Apply explicit inclusion rules for audits, targets and management language without another output dimension.

Scope boundaries and mechanism families are grounded in the fixed sources in [sources.md](sources.md). The five-field structure, exact enums, inclusion rules and aggregation are research operationalizations, not an official validated scale. CDR preserves the combined removal/offset bucket and is not gross S1 reduction.

## Illustrations

A single project may produce two entries only if the excerpt supports both. For example, a described gas-boiler electrification project with separately supported purchased-energy savings can yield:

```json
{
  "actions": [
    {
      "tier1": "S1",
      "tier2": "electrification",
      "actor": "own_operations",
      "implementation": "operational_timing_unclear",
      "source_type": "stationary_combustion"
    },
    {
      "tier1": "S2",
      "tier2": "purchased_energy_efficiency",
      "actor": "own_operations",
      "implementation": "operational_timing_unclear",
      "source_type": "purchased_energy"
    }
  ]
}
```

Electrification alone does not imply the second entry. Two entries are not two projects.

An operational own boiler upgrade plus a planned customer product change:

```json
{
  "actions": [
    {
      "tier1": "S1",
      "tier2": "direct_energy_efficiency",
      "actor": "own_operations",
      "implementation": "operational_timing_unclear",
      "source_type": "stationary_combustion"
    },
    {
      "tier1": "S3D",
      "tier2": "c11_use_phase",
      "actor": "other_parties",
      "implementation": "planned_underway",
      "source_type": "unclear"
    }
  ]
}
```

No relevant action: `{"actions": []}`. A concrete own boiler upgrade with unresolved implementation can receive the direct_energy_efficiency category and implementation=unclear. Operating solar without an identifiable displaced source cannot be forced into either solar category.

## Downstream contract (production integration outstanding)

1. Validate exact fields, enum values and types. Missing/failed responses remain missing; never convert them into empty lists.
2. Check each returned tier1 against taxonomy.json's mapping for its returned tier2. Preserve raw mismatches and report them for review; do not silently overwrite the label and declare the response valid. Resolve mismatches before the main regression export, or mark affected output invalid/missing with coverage reported. Agreement is not a hallucination/accuracy test by itself.
3. For valid entries, derive category-any and each of the five implementation indicators. Define any_operational as newly_operational OR ongoing_operational OR operational_timing_unclear. Retain the components so uncertainty about onset is not conflated with uncertainty about operation. Actor and source_type conditions apply within the same entry before ANY aggregation to chunks and company-years. Do not form cross-products between distinct entries.
For example, operational own-S1 combustion evidence requires tier1=S1, actor=own_operations, an operational implementation value and source_type in {stationary_combustion, mobile_combustion}, all on the same entry. Keep unclear-source operational entries in the overall operational measure, but not in known-source subgroups; report their coverage separately. These are documented aggregation rules, not yet production code.

4. Broad scope indicators are ANY over valid matching entries. Preserve both the returned and expected scope labels in diagnostic data. Category-described indicators are not equivalent to legacy's intended implementation-only measure.
5. Collapse exact duplicate entries. Neither entries, distinct category assignments nor repeated passages are distinct-project counts. Retain existing report-year mapping, pooling and lag conventions.
6. Newly operational evidence can be examined separately, but these labels do not establish a complete first-adoption history or by themselves justify an event study. Keep company-year coverage and unresolved implementation diagnostics. A firm-year can have operational and planned evidence simultaneously. Predetermine which measures enter headline versus secondary analysis rather than choose by resulting significance.

Parser/validator, panel/regression/report integration and full-run preparation remain outstanding. The definition stays draft until those are ready; no paid batch has been launched.
