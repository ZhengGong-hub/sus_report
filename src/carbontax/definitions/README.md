# Extraction definitions are independent of run IDs

| Run configuration | Definition | Postprocessor |
| --- | --- | --- |
| run_test_trucost.yaml | legacy | legacy |
| run_trucost_v1.yaml | legacy | legacy |
| run_trucost_v2.yaml | legacy | legacy |
| run_trucost_v3.yaml | source_aligned (draft) | source_aligned (not implemented) |

`legacy/prompt.txt` and `legacy/schema.json` were recovered from submitted requests, then checked against every request in V1 and V2 (221,026 each). They are the exact prompt string and JSON schema object sent to the API. JSON whitespace in the saved schema is reformatted; semantics are identical. `legacy/taxonomy.py` preserves the current historical taxonomy builder and metadata. `carbontax.taxonomy` remains a compatibility re-export for legacy panel/report code; do not point it at source_aligned.

The names describe independent methodological definitions, not chronological run numbers. A run YAML selects both fields:

```yaml
extraction:
  definition: legacy
  postprocessor: legacy
```

The registry checks integrity hashes and refuses mismatched processors or draft definitions. Legacy flat-boolean processing lives in `carbontax/postprocessing/legacy.py`. The source-aligned prompt, schema, cited coding guide and source register are now available for review. Its five-field category-assignment parser and downstream panel/report integration must be implemented before that definition is marked ready. No placeholder silently falls back to legacy processing.

For newly prepared runs, `definition_manifest.json` records the definition and postprocessor hashes, complete run configuration (when using the stage entry point), Git revision, and hashes of a copied source/dependency snapshot. `definition_snapshot/` preserves the exact prompt, schema, taxonomy, processing code and shared pipeline source. Preparation refuses to overwrite existing request shards. Download/parse and submit entry points check the selected definition against the manifest when present. Historical runs predate manifests and are supported through legacy selection; their original requests and responses remain untouched.

Published definition files must not be edited in place. For a methodological revision, create a separately named definition/revision with its own processor and registry entry, then select it in a new run YAML. `source_aligned` is the reserved name for the upcoming source-based extraction design. Model parameters, keyword selection, sample choices and paths remain run-level configuration.

These are normal repository files, eligible for version control. This change does not commit or push them. The separate V2 preservation archive also remains available under output/reproducibility/.
