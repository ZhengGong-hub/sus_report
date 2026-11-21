"""Replay archived V2 in a separately extracted snapshot; never submit API jobs."""
import argparse
import hashlib
import json
from pathlib import Path
import sys

p = argparse.ArgumentParser(description=__doc__)
p.add_argument('--root', required=True, type=Path, help='Directory containing the extracted snapshot')
p.add_argument('--stage', choices=['verify', 'panel', 'regression', 'all'], default='verify')
a = p.parse_args()
root = a.root.resolve()
bundle = Path(__file__).resolve().parent
original = bundle.parents[2]
if root == original or original in root.parents:
    p.error('Extract outside the original project so replay cannot overwrite production results.')
manifest = json.loads((bundle/'manifest.json').read_text())
# Always check all frozen inputs before performing any replay.
for rec in manifest['files']:
    f = root/rec['path']
    h = hashlib.sha256()
    with f.open('rb') as stream:
        for block in iter(lambda: stream.read(8*1024*1024), b''):
            h.update(block)
    if h.hexdigest() != rec['sha256']:
        raise SystemExit(f'Checksum mismatch: {f}. Use a fresh extraction.')
print(f'Verified {len(manifest["files"])} files.', flush=True)
if a.stage == 'verify':
    raise SystemExit(0)
import os
os.chdir(root)
sys.path.insert(0, str(root/'src'))
from carbontax.config import load_run_config, stage_section
cfg = load_run_config('config/run_trucost_v2.yaml')
assert cfg['run_name'] == 'trucost_v2'
if a.stage in ('panel','all'):
    from carbontax.regression.panel_builder import PanelBuilder
    PanelBuilder(cfg['run_name'], stage_section(cfg,'regression')['panel'], cfg['data']).run()
if a.stage in ('regression','all'):
    from carbontax.regression.regressor import Regressor
    Regressor(cfg['run_name'], stage_section(cfg,'regression')['specs']).run()
