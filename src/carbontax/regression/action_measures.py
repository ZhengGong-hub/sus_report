"""Action encodings shared by estimation and presentation (no YAML switch needed)."""

ACTION_MEASURES = {
    "dummy": "Dummy",
    "share_total_chunk": "Share of total chunks",
    "share_filtered_chunk": "Share of filtered chunks",
}


def canonical_term(term):
    for suffix in ("_share_total_chunk", "_share_filtered_chunk"):
        if term.endswith(suffix):
            return term.removesuffix(suffix) + "_any"
    return term


def action_terms(terms, action_measure):
    if action_measure not in ACTION_MEASURES:
        raise ValueError(f"Unknown action measure: {action_measure}")
    return [t if action_measure == "dummy" else t.removesuffix("_any") + "_" + action_measure
            for t in terms]


def measures_for_cell(window, lag):
    # Preserve the complete existing dummy grid; share comparisons focus on w1, lag 0/1.
    return list(ACTION_MEASURES) if window == 1 and lag in (0, 1) else ["dummy"]
