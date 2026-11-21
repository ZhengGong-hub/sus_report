# Stage 2 — prepare_batch_input

1. Run `carbontax-prepare` (one command, local only) → get, in `batch_folder/<run>/`:
   - `batch_ref.parquet` — filtered chunks + company join keys,
   - `batch.jsonl` — one OpenAI batch request per chunk,
   - `batch_jsonl_summary.md` — composition/token/cost report + skipped PDFs.

`prepare_batch_input.reasoning_effort` is optional: omitted or YAML `null` leaves
the model default unchanged. The string `"none"` explicitly disables reasoning.
For `gpt-6-luna` with `temperature: 0`, set `reasoning_effort: "none"`; this
combination also works with `gpt-5.4-nano`. With an explicit reasoning effort
other than `"none"`, use `temperature: null` to omit temperature from requests.
Supported effort levels depend on the selected model.

Changing these settings requires regenerating batch input files before submission.
Existing batch files are not updated by editing YAML. Update the configured Batch
input-token price when changing models; this price is only for cost estimates.
