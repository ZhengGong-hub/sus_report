"""Select definitions by identity, validate frozen assets, and pin them to a run."""
from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

ROOT = Path(__file__).resolve().parent


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


@dataclass
class Definition:
    name: str
    directory: Path
    metadata: dict

    @property
    def prompt(self) -> str:
        return (self.directory / 'prompt.txt').read_text()

    @property
    def schema(self) -> dict:
        return json.loads((self.directory / 'schema.json').read_text())

    @property
    def processor_path(self) -> Path:
        return ROOT.parent / 'postprocessing' / f'{self.name}.py'

    def fingerprints(self) -> dict:
        files = list(self.metadata['sha256']) + ['definition.json']
        result = {name: digest(self.directory / name) for name in files}
        result['postprocessor.py'] = digest(self.processor_path)
        return result

    def row_processor(self):
        # Explicit registry: never interpret arbitrary YAML text as an import path.
        if self.name == 'legacy':
            from carbontax.postprocessing.legacy import flatten_row
            return flatten_row
        if self.name == 'source_aligned':
            from carbontax.postprocessing.source_aligned import flatten_row
            return flatten_row
        raise ValueError(f'No postprocessor registered for {self.name}')

    def verify_run(self, run_name: str) -> None:
        path = Path('batch_folder') / run_name / 'definition_manifest.json'
        if not path.exists():
            if self.name != 'legacy':
                raise ValueError('Run has no pinned definition manifest')
            return  # Historical runs predate manifests; archived requests remain authoritative.
        saved = json.loads(path.read_text())
        if saved['definition'] != self.name or saved['fingerprints'] != self.fingerprints():
            raise ValueError('Run definition/postprocessor changed; use a new definition and run ID.')

    def freeze_run(self, run_name: str, settings: dict) -> None:
        run = Path('batch_folder') / run_name
        path = run / 'definition_manifest.json'
        if path.exists():
            self.verify_run(run_name)
            if json.loads(path.read_text())['settings'] != settings:
                raise ValueError('Run settings changed; use a new run ID.')
            return
        frozen = run / 'definition_snapshot'
        frozen.mkdir(parents=True, exist_ok=False)
        for name in self.metadata['sha256']:
            shutil.copyfile(self.directory / name, frozen / name)
        shutil.copyfile(self.directory / 'definition.json', frozen / 'definition.json')
        shutil.copyfile(self.processor_path, frozen / 'postprocessor.py')
        # Save current shared pipeline source as well, since postprocessing depends on it.
        shutil.copytree(ROOT.parent, frozen / 'src' / 'carbontax',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        code = {str(p.relative_to(frozen)): digest(p)
                for p in (frozen / 'src').rglob('*') if p.is_file()}
        try:
            commit = subprocess.check_output(['git','rev-parse','HEAD'], text=True, stderr=subprocess.DEVNULL).strip()
            diff = subprocess.check_output(['git','diff','HEAD','--','src','config','pyproject.toml'], text=True)
        except (OSError, subprocess.CalledProcessError):
            commit, diff = None, ''
        (frozen/'working_tree.patch').write_text(diff)
        for dependency in ('pyproject.toml','uv.lock'):
            if Path(dependency).exists():
                shutil.copyfile(dependency, frozen/dependency)
                code[dependency] = digest(frozen/dependency)
        path.write_text(json.dumps({'definition':self.name, 'revision':self.metadata['revision'],
            'postprocessor':self.name, 'fingerprints':self.fingerprints(),
            'settings':settings, 'git_commit':commit, 'source_snapshot_sha256':code}, indent=2)+'\n')


def load_definition(selection: dict | None = None) -> Definition:
    if selection is None:
        selection = {'definition': 'legacy', 'postprocessor': 'legacy'}
    if not isinstance(selection, dict) or set(selection) != {'definition', 'postprocessor'}:
        raise ValueError('Extraction selection requires definition and postprocessor keys')
    name = selection['definition']
    if name not in ('legacy','source_aligned'):
        raise ValueError(f'Unknown extraction definition: {name}')
    directory = ROOT/name
    metadata = json.loads((directory/'definition.json').read_text())
    if selection.get('postprocessor') != metadata['postprocessor']:
        raise ValueError('Extraction definition and postprocessor must match')
    for filename, expected in metadata['sha256'].items():
        if digest(directory/filename) != expected:
            raise ValueError(f'Frozen definition modified: {name}/{filename}')
    if metadata['status'] != 'ready':
        raise ValueError(f'{name} is a draft: production postprocessing/integration is not ready.')
    result = Definition(name, directory, metadata)
    if digest(result.processor_path) != metadata['postprocessor_sha256']:
        raise ValueError(f'Frozen postprocessor modified: {name}')
    return result
