# Source-aligned compact flags: coding guide

Review draft, 17 November 2026. Definition: `source_aligned`; first intended run: `trucost_v3`. This revision replaces the action-record proposal with Tier-1/Tier-2 booleans and compact category assessments. Governance is removed. The former proposal is retained only under `alternatives/action_records/`.

## Output and methodological basis

The response contains `tier1`, `tier2`, and `assessments`. There are five scope flags and 37 detailed flags. Assessments are sparse category summaries, not action records. They cover positive categories and discussed planned/uncertain/excluded candidates. Each supplies a decision, selected-evidence timing, one or two exact quotations, an issue code and a short evidence-based reason. No arbitrary numeric confidence score, project inventory, governance block or long reasoning narrative is requested.

GHG Protocol supplies source/boundary distinctions; ESRS E1 supplies examples of mitigation mechanisms; GRI 305-5 informs implemented-action and scope linkage. Our categories, boolean rules and aggregation remain research operationalizations, not a validated scale mandated by those sources. [sources.md](sources.md) records exact editions and references. Source-aligned classifications describe actions intended to address emissions; they do not establish realized or causal reductions.

## Changes from legacy

| Legacy | Source-aligned |
|---|---|
| energy_efficiency always S1 | direct_energy_efficiency (S1) versus purchased_energy_efficiency (S2) |
| onsite_renewables always S1 | onsite_renewables_direct (S1) versus onsite_renewables_purchased (S2), depending on displaced source |
| Electrification potentially bundled with fuel switching | Explicit electrification (S1), where own combustion is displaced |
| Broad flags may be independently positive | Tier-1 is the deterministic OR of assigned Tier-2 flags |
| Unitemised broad scope action | Explicit other_direct_action / other_purchased_energy_action / other_upstream_action / other_downstream_action; same evidence threshold |
| Governance booleans | Removed from this definition only |
| No evidence | Sparse category assessment with quotation, decision and short reason |

All other legacy measure IDs remain, but scope/implementation rules are clarified in the prompt. `taxonomy.json` is the authoritative category-to-scope mapping. Retaining an ID does not guarantee measurement equivalence with legacy. CDR retains the combined removal/offset bucket for compatibility; it must not be interpreted as a direct-emissions reduction.

## Eligibility

True requires a concrete implemented/in-use mitigation measure supported for the reporting period. Explicit ongoing practices and new implementations both qualify. Current descriptive language can establish ongoing operation without an exact year. Plans, approvals, installation work without operation, ceased measures, historical installation alone, targets, emissions outcomes alone and unresolved timing do not qualify.

For own S1/S2, the text must support the relevant source and ownership/control or inventory boundary. Do not infer fuel type from a generic “energy” claim. Do not infer that owned solar reduces S1. Electricity demand added by electrification is not a second positive S2 mitigation flag. Mixed-scope actions may receive multiple flags only with independent evidence for each qualifying mitigation mechanism.

Audits, certifications and monitoring alone are not physical S1/S2 measures. Actual operational adjustments resulting from them can qualify. Category-specific upstream activities such as implemented supplier engagement may qualify without evidence of supplier emissions reductions. Energy procurement and offsets use actual implementation/purchase rules. A claimed saving is never required for eligibility.

Unresolved source/boundary/status/timing means false for the affected category. Relevant uncertain/planned/excluded cases are retained in assessments, including measure=null when the source/category cannot be assigned without guessing. Thus false means absence of qualifying evidence, not demonstrated absence of company action. Malformed/failed model responses remain missing data, never all-false observations.

## Assessment and consistency contract for post-processing

- Validate exact schema keys and boolean types. No governance/action-record objects. Each non-null measure occurs at most once; its boolean is true exactly when decision=qualifies. Every true flag needs that assessment. Null measure cannot qualify.
- For competing evidence within a category: qualifies takes priority, then uncertain, then planned, then excluded. Preserve only a selected supporting example. Consequently these assessments cannot enumerate every plan or rejected case alongside a positive category.
- Require one or two exact, nonempty quote substrings of the report text for every assessment. Check reason is nonempty; the prompt requests one short factual justification. Quotations and reasons enable review, not automatic proof of semantic correctness.
- Qualifies requires timing=new/ongoing and issue=none. New needs explicit reporting-period implementation; ongoing accepts explicit present-tense operation without a repeated year. Otherwise retain timing=unclear and decision=uncertain if period linkage matters. Historical-only/ceased evidence is excluded; planned uses timing=not_applicable. A missing calendar year is not itself uncertainty about present operation.
- The timing refers to one selected example. Do not construct an exhaustive adoption history or mutually exclusive firm-year new/ongoing indicators from it.
- Recompute Tier-1 OR from taxonomy.json. Preserve/flag returned-Tier-1 disagreement for review; do not treat an inconsistent model response as validated data. other_* requires a specific intervention/source outside named categories, never generic scope language.
- Flatten flags for regression, and retain assessment decision/issue/reason/quotes separately. At company-year level aggregate confirmed category flags with ANY; retain any uncertain/planned assessment indicators as diagnostics. An uncertainty diagnostic may coexist with a confirmed positive from another chunk. Do not treat repeated category mentions as project counts.
- Missing/failed responses remain missing. An absent assessment for a false category means no relevant candidate was identified by the extractor, not independently verified absence. The distinction between no mention and uncertainty depends on extraction quality.

### Report context and comparability

The active request builder currently sends chunk text only. Do not pretend additional metadata is available. Explicit current-use language qualifies without extra context. Before full-run preparation, supply a clearly delimited REPORT_CONTEXT containing available verified report-period metadata, with explicit unknown values where unavailable. Derive it from filing metadata; never infer report period from publication date alone. Keep the report excerpt unchanged and separate from metadata. Do not include emissions outcomes, firm-size filters, or regression results.

Adding report context changes the request relative to V2 and must be recorded in the run manifest. V2-versus-V3 would then test the combined revised measurement procedure, not just changed category wording. The context wrapper, validator and downstream integration remain outstanding; the definition stays draft. No paid pilot is required.

## Examples (researcher-authored)

| Excerpt | Positive category, assuming the stated company boundary |
|---|---|
| “This year we optimized combustion in our natural-gas boiler.” | direct_energy_efficiency; S1 |
| “We continue to use LEDs supplied by purchased grid electricity.” | purchased_energy_efficiency; S2 |
| “We installed rooftop solar this year.” | Both false; null-measure uncertain assessment for displaced source |
| “This year we replaced our diesel generator with solar.” | onsite_renewables_direct; S1 |
| “Our rooftop solar now replaces purchased grid electricity.” | onsite_renewables_purchased; S2; no inferred market-based emissions amount |
| “This year we replaced our diesel trucks with electric trucks.” | electrification; S1; not automatically S2 |
| “The board approved a boiler replacement.” | False plus planned assessment: not yet operational |
| “We completed an energy audit this year.” | False plus excluded assessment for audit alone |
| “Our teams repaired methane leaks at our facility this year.” | methane_fugitive; S1 |
| “We installed the boiler in 2010.” | None without current-period action/operation evidence |
| “Our new product saves customers fuel.” | c11_use_phase if an implemented offering/current product is supported; not own S1 |
| “We cut Scope 1 emissions by 20%.” | None: no intervention described |

## Reproducibility

Legacy files remain immutable. Freeze the compact prompt/schema/taxonomy/processing rules before V3 results. Keep V2 chunks and model settings for the planned comparison. This is a prospective definition for an exploratory follow-up, not retroactive preregistration. No paid pilot is required or has been run. This document makes no promise of a negative coefficient.
