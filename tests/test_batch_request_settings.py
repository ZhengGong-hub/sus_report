import unittest
from unittest.mock import patch

from carbontax.config import load_run_config
from carbontax.prepare_batch_input.preparer import BatchInputPreparer


class BatchRequestSettingsTest(unittest.TestCase):
    def make_preparer(self, **overrides):
        cfg = load_run_config("config/run_test_trucost.yaml")
        section = dict(cfg["prepare_batch_input"], **overrides)
        # Request construction needs neither PDF parsing nor tokenizer downloads.
        with patch("carbontax.prepare_batch_input.preparer.PDFParser"), \
             patch("carbontax.prepare_batch_input.preparer.RecursiveTextSplitter"):
            return BatchInputPreparer("test", section, cfg["data"])

    def request(self, prep):
        return prep._build_request("123_0", "Report text", {"name": "test"}, "Extract actions")

    def test_legacy_nano_request_unchanged(self):
        request = self.request(self.make_preparer())
        self.assertEqual(request, {
            "custom_id": "123_0", "method": "POST", "url": "/v1/chat/completions",
            "body": {
                "model": "gpt-5.4-nano", "temperature": 0,
                "messages": [{"role": "system", "content": "Extract actions"},
                             {"role": "user", "content": "Report text"}],
                "response_format": {"type": "json_schema", "json_schema": {"name": "test"}},
            },
        })

    def test_explicit_none_with_zero_temperature_for_both_models(self):
        for model in ("gpt-5.4-nano", "gpt-6-luna"):
            with self.subTest(model=model):
                body = self.request(self.make_preparer(model=model, reasoning_effort="none"))["body"]
                self.assertEqual(body["model"], model)
                self.assertEqual(body["temperature"], 0)
                self.assertEqual(body["reasoning_effort"], "none")

    def test_null_parameters_are_omitted(self):
        body = self.request(self.make_preparer(temperature=None, reasoning_effort=None))["body"]
        self.assertNotIn("temperature", body)
        self.assertNotIn("reasoning_effort", body)

    def test_reasoning_requires_temperature_omitted(self):
        for model in ("gpt-5.4-nano", "gpt-6-luna"):
            with self.subTest(model=model):
                with self.assertRaisesRegex(ValueError, "temperature: null"):
                    self.make_preparer(model=model, reasoning_effort="low")
                body = self.request(self.make_preparer(model=model, reasoning_effort="low", temperature=None))["body"]
                self.assertEqual(body["reasoning_effort"], "low")
                self.assertNotIn("temperature", body)

    def test_invalid_effort_rejected(self):
        with self.assertRaisesRegex(ValueError, "Invalid reasoning_effort"):
            self.make_preparer(reasoning_effort="typo")

    def test_v1_config_builds_luna_request(self):
        cfg = load_run_config("config/run_trucost_v1.yaml")
        body = self.request(self.make_preparer(**cfg["prepare_batch_input"]))["body"]
        self.assertEqual(body["model"], "gpt-6-luna")
        self.assertEqual(body["temperature"], 0)
        self.assertEqual(body["reasoning_effort"], "none")


if __name__ == "__main__":
    unittest.main()
