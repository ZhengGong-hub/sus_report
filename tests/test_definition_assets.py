"""Offline checks for drift between draft assets; these do not test LLM accuracy."""
import hashlib
import json
import re
import unittest

from carbontax.definitions.registry import ROOT


class DefinitionAssetsTest(unittest.TestCase):
    def setUp(self):
        self.directory = ROOT / 'source_aligned'
        self.metadata = json.loads((self.directory / 'definition.json').read_text())
        self.schema = json.loads((self.directory / 'schema.json').read_text())['schema']
        self.item = self.schema['properties']['actions']['items']

    def test_assets_and_postprocessor_are_pinned(self):
        self.assertEqual(self.metadata['status'], 'ready')
        processor = self.directory.parents[1] / 'postprocessing' / 'source_aligned.py'
        self.assertEqual(hashlib.sha256(processor.read_bytes()).hexdigest(), self.metadata['postprocessor_sha256'])
        for name, expected in self.metadata['sha256'].items():
            with self.subTest(asset=name):
                actual = hashlib.sha256((self.directory / name).read_bytes()).hexdigest()
                self.assertEqual(actual, expected)

    def test_prompt_taxonomy_and_schema_do_not_drift(self):
        taxonomy = json.loads((self.directory / 'taxonomy.json').read_text())
        props = self.item['properties']
        self.assertEqual(set(props), {'tier1', 'tier2', 'actor', 'implementation', 'source_type'})
        self.assertEqual(set(props), set(self.item['required']))
        self.assertFalse(self.item['additionalProperties'])
        self.assertEqual(set(props['tier2']['enum']), set(taxonomy['measure_scope']))
        self.assertEqual(set(props['tier1']['enum']), set(taxonomy['measure_scope'].values()))
        prompt = (self.directory / 'prompt.txt').read_text()
        self.assertLessEqual(len(prompt.split()), 800)
        categories = prompt.split("CATEGORIES\n", 1)[1].split("SOURCE_TYPE:", 1)[0]
        labels = [line.strip().split(':', 1)[0] for line in categories.splitlines()]
        for category in taxonomy['measure_scope']:
            self.assertEqual(labels.count(category), 1, category)
        for field in ('actor', 'implementation', 'source_type'):
            for value in props[field]['enum']:
                self.assertIn(value + ':', prompt)

    def test_documented_examples_follow_active_contract(self):
        guide = (self.directory / 'coding_guide.md').read_text()
        examples = re.findall(r'```json\n(.*?)\n```', guide, re.S)
        self.assertTrue(examples)
        mapping = json.loads((self.directory / 'taxonomy.json').read_text())['measure_scope']
        for example in examples:
            value = json.loads(example)
            self.assertEqual(set(value), {'actions'})
            for entry in value['actions']:
                self.assertEqual(set(entry), set(self.item['required']))
                for key, val in entry.items():
                    self.assertIn(val, self.item['properties'][key]['enum'])
                self.assertEqual(entry['tier1'], mapping[entry['tier2']])


if __name__ == '__main__':
    unittest.main()
