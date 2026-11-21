# Source-aligned action coding guide

Review draft, 17 November 2026. Definition ID: `source_aligned`; intended first run: `trucost_v3`. This is a measurement protocol, not a claim of standards compliance or causal effectiveness. Prompt/schema are prepared for review; production parsing, panel integration and full-run preparation remain outstanding. No model trial or batch has been submitted.

## Research construct and provenance

Measure disclosed, implemented interventions with a mechanism targeting the reporting company's direct emission sources. Record intentions and uncertain evidence separately. Do not require a quantified saving, a claim of success, or a falling emissions outcome. No emissions outcome, coefficient, or p-value is supplied to the extractor.

The standards establish accounting distinctions and reporting concepts; they do not prescribe this NLP schema. Our enums, status tests, ambiguity rules, evidence requirements and aggregation are researcher-defined operationalizations. The standards describe emissions accounting; assigning an action to a targeted source is our application of those boundaries, not an official taxonomy of all interventions. Full source references and limitations are in [sources.md](sources.md).

| Dimension | Foundation | Operational decision |
|---|---|---|
| Affected source and organizational boundary | GHG Protocol (2004), Chapters 3, 4 and 6 | Extract the source displaced/changed, not the scope suggested by the action's name or location |
| Intervention mechanism | ESRS E1 (2023), AR 19(b) | Separate mechanisms from source labels; allow multiple mechanisms per intervention |
| Implementation and scope linkage | GRI 305 (2016), Disclosure 305-5 and guidance | Preserve plans, work in progress, operation and uncertain status separately |
| Onsite generation | GHG Protocol Scope 2 Guidance (2015), Chapter 5 | Identify what energy source is displaced; no automatic S1 assignment |
| Evidence, uncertainty, timing and aggregation | Research protocol specified here | Exact quotations; no fabricated dates; explicit deterministic inclusion rules |

## Coding sequence

1. Identify a concrete intervention or mitigation-management activity. A percentage target or emissions total alone is not an intervention. Record a specific future project as planned rather than operational.
2. Identify whose activity changes. Use stated ownership/control or inventory treatment; leased/shared assets may remain unclear. Separate own operations from products used by customers, suppliers, or other third parties.
3. Identify the mechanism and targeted source independently. Technical interpretation of explicitly described equipment is allowed (e.g. combustion in a gas boiler); inventing an energy source, ownership arrangement or implementation date is not.
4. Code status and reporting-period relationship independently. Record explicit actual implementation years only. Continued operation must be supported by current/continuing language; an isolated historical installation is not enough.
5. Attach short exact quotations sufficient to audit the coding. Record unresolved dimensions separately, preserving information that is clear.

All schema fields are required; nullable fields explicitly use null. Mechanisms and targeted_sources must be nonempty lists of unique labels. Use unspecified alone when the relevant information is absent. Evidence must contain one or two nonempty exact substrings of the supplied excerpt. Secondary effects and ambiguity can be empty. These content constraints require local validation in addition to structural JSON validation.

## Mechanisms and action kinds

ESRS-derived mechanism families: energy_efficiency, electrification, fuel_switching, renewable_energy, product_material_change and supply_chain_decarbonisation. The product/material label is an adaptation, not a verbatim ESRS category.

Additional research subcodes distinguish fugitive_control, process_change, carbon_capture and operational_practice. They describe interventions against source types, not additional official GHG scopes. management, procurement, removal and offset preserve distinct activity types. other and unspecified prevent forced assignments. Mechanisms are multi-label: electrification can accompany an equipment-efficiency improvement. A company-year with two mechanisms is not necessarily a company-year with two distinct projects.

Physical interventions include specific operational changes such as equipment shutdown or anti-idling practices, not only capital investment. Audits, certifications and monitoring without a described operational adjustment remain management activities. Procurement, atmospheric removal and offsets are retained but excluded from the main physical direct-S1 indicator. Source capture at an owned process is distinct from atmospheric removal. Do not infer net emissions benefits from fuel switching, electrification, biomass, CHP or capture; record the described target and preserve accounting uncertainty.

## Status and timing

| Field/value | Meaning |
|---|---|
| operational | Implemented/in use; applies to an operating pilot too |
| underway | Construction/installation underway; no evidence of operation |
| planned_approved | Named proposed/approved intervention |
| ceased | Explicitly discontinued |
| unclear | Insufficient evidence of status |
| new_in_reporting_period | Explicitly implemented during the report's period |
| ongoing_in_reporting_period | Explicit current/continuing operation of an existing measure |
| historical_only | Past action, without evidence of operation in the report period |
| timing=unclear | Reporting-period relationship cannot be established |

Do not impose an arbitrary maximum age on ongoing interventions. First disclosure is not an adoption date. implementation_year excludes planned years and unresolved date ranges. time_text preserves statements such as “since 2018” or “over the past three years” without inventing a point date. Chunk-only context may leave timing unresolved; do not silently treat unresolved timing as current.

## Predefined downstream indicators (implementation contract)

For each valid action record, define a **current operational direct-S1 intervention** when all conditions hold:

- action_kind = physical_intervention;
- boundary = own_operations;
- targeted_sources includes at least one of the four s1_* sources;
- status = operational;
- timing is new_in_reporting_period or ongoing_in_reporting_period;
- ambiguity excludes mechanism, source, boundary, status and conflict; required evidence passes validation.

A missing calendar year alone does not exclude a currently operating intervention. Define a secondary **operational direct-S1, timing unresolved** indicator for otherwise qualifying records with timing=unclear. Keep it separate from the main indicator; historical_only and ceased never enter either. Define new and ongoing indicators separately and disaggregate by source type and mechanism. Use identical eligibility rules for all source-type dummies. Do not select one of these measures after seeing its p-value and present it as prespecified.

The chunk indicator is any qualifying action. The company-year indicator is any qualifying chunk under the existing report-year mapping, pooling and lag rules. No extra minimum number of passages/projects is required. Repeated descriptions cannot increase an ANY indicator. Distinct-source and distinct-mechanism breadth count unique labels, not passage counts. Do not report unique-project counts unless a separate auditable cross-chunk project-linkage procedure is implemented; site/project text is retained for that purpose.

Mixed own/value-chain records do not qualify until separable evidence supports an own-operations record. Physical interventions can target multiple sources; count the supported S1 target even if a different source increases. This is not evidence that total corporate emissions fell.

Missing/failed model responses are missing data, never zero. A valid empty actions list means no qualifying evidence in that excerpt, not no real-world action. Retain coverage and ambiguity diagnostics. Only complete successfully parsed runs enter the main analysis; do not convert incomplete company-year coverage into negative labels. Existing report/chunk availability and selection limitations remain.

## Illustrative boundary cases

These are researcher-authored examples, not quotations from the standards or observations in the estimation sample.

| Evidence example | Coding consequence |
|---|---|
| “This year we optimized combustion in our natural-gas boiler.” | Physical efficiency; own S1 stationary; operational/new; main indicator positive |
| “We continue to use LEDs supplied by purchased grid electricity.” | Efficiency targeting S2; ongoing; no direct-S1 flag |
| “We installed rooftop solar this year.” | Renewable mechanism/new operation; displaced source unspecified; no automatic S1 flag |
| “This year we replaced our diesel generator with solar.” | Renewable mechanism targeting S1 stationary; new operational own intervention |
| “Our company diesel trucks were replaced with electric trucks this year; grid purchases increased.” | Electrification targeting S1 mobile; record secondary S2 increase; no claim of net reduction |
| “The board approved a boiler replacement.” | Planned_approved; excluded from operational indicator |
| “We completed an energy audit this year.” | Operational management activity; not a physical intervention |
| “Our teams repaired methane leaks at our facility this year.” | Fugitive control; own S1 fugitive; operational/new |
| “We installed the boiler in 2010.” | Historical action; continued current operation unsupported |
| “Our new product saves customers fuel.” | Downstream mechanism; not company-own S1 |
| “We cut Scope 1 emissions by 20%.” | No action described; do not infer an intervention |
| “We have a certified environmental management system.” | Management evidence; never a physical intervention solely because certified |

## Relation to legacy and launch conditions

Legacy forces energy efficiency/onsite generation into S1 and returns separate broad and Tier-2 booleans. This definition returns action records and derives flags downstream. It is a substantive measurement change, not a drop-in parser replacement. It also does not reproduce legacy governance booleans or all 30 legacy action categories; retain those historical variables separately if needed, explicitly labeled by definition. No broad S1 flag is independently elicited.

Before full submission: implement/verify the action validator, source-specific aggregation, missingness handling and downstream regression/report labels; reuse the V2 chunk universe/model settings; record actual token counts and immutable definition hashes. The first full run will still be exploratory with respect to the already-observed old/new discrepancy. Freezing now is prospective for V3, not retroactive preregistration of the entire study. No paid pilot is required by this protocol.
