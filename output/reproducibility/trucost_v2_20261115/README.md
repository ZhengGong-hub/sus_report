# V2 preservation snapshot — 2026-11-15

No V3 changes or API submissions were made while creating this snapshot.

## What is preserved

- Exact submitted request shards: embedded prompts, response schemas, model and generation parameters, chunk text and custom IDs.
- Saved raw responses, parsed labels, batch database, chunk references, regression panels/results and report.
- V2 YAML (plus other configuration files), current source code/tests, pyproject.toml and uv.lock.
- Input datasets and filing mapping needed to rebuild the panel and regressions.
- SHA-256 checksum for every archived file, archive checksum, Git revision/status, Python/platform and installed package versions.

The archived source is the code present on the preservation date. It is not a claim that this code is identical to the code when V2 originally ran. Saved requests/responses/results are the historical record. Original PDFs, credentials and the virtual environment are excluded. Replay begins from saved chunks/labels; re-chunking PDFs is not covered. This local archive is not an off-device backup.

## Restore and reproduce existing results without model costs

From the original project root, extract to a NEW directory outside the project:

```sh
mkdir /private/tmp/trucost_v2_replay_20261115
tar -xzf output/reproducibility/trucost_v2_20261115/v2_snapshot.tar.gz -C /private/tmp/trucost_v2_replay_20261115
.venv/bin/python output/reproducibility/trucost_v2_20261115/replay_v2.py --root /private/tmp/trucost_v2_replay_20261115
```

The default command verifies every extracted file. Saved results are immediately available in the extracted `batch_folder/trucost_v2/regression/`.

To rebuild the panel and rerun regressions, replace the final command with:

```sh
.venv/bin/python output/reproducibility/trucost_v2_20261115/replay_v2.py --root /private/tmp/trucost_v2_replay_20261115 --stage all
```

This uses the extracted source and explicitly selects V2, bypassing stage entry points that currently default to the old run. It writes only within the extracted copy. Use a fresh extraction for each replay because verification checks original result files too. `--stage regression` uses the saved panel. No paid API calls are made by this helper.

The current .venv is used in these commands; its installed versions are listed in manifest.json. For a future machine, restore the locked environment using uv.lock and compare against that manifest. Numerical identity after dependency/platform changes is not guaranteed. The full regression replay has not been executed as part of preservation; archive contents and helper syntax are verified separately.

## Rerunning the language model

The archived batch_files contain exact original requests, so no prompt regeneration is needed. A fresh paid submission must use a separate run folder and fresh tracking database, not V2's historical batch_status.db. Identical requests and temperature zero do not guarantee identical model responses or future model availability. Exact replication of the existing empirical results uses the preserved responses.

## V3 isolation

Keep this snapshot and batch_folder/trucost_v2 unchanged. V3 should use separate configuration, versioned prompt/schema and batch output paths. Do not regenerate V2 requests from modified shared taxonomy code.
