import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from scripts.import_pvq import build_catalog


ROOT = Path(__file__).resolve().parents[1]


class ImportTests(unittest.TestCase):
    def test_modified_source_requires_explicit_version_review(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            path = root / "docs/references/schwartz/pvq-rr-en.docx"
            path.parent.mkdir(parents=True)
            path.write_bytes(b"changed source")
            with self.assertRaisesRegex(ValueError, "해시"):
                build_catalog(root=root)

    def test_imports_four_complete_ordered_forms_from_supplied_documents(self):
        catalog = build_catalog()
        self.assertEqual(len(catalog["forms"]), 4)
        for form in catalog["forms"]:
            self.assertEqual([item["id"] for item in form["items"]], list(range(1, 58)))
            self.assertEqual(len(form["response_options"]), 6)
            self.assertEqual([o["value"] for o in form["response_options"]], [1, 2, 3, 4, 5, 6])
            self.assertTrue(all(item["text"] for item in form["items"]))
            self.assertTrue(form["instructions"])

    def test_floating_header_is_excluded_but_original_punctuation_is_kept(self):
        forms = {f["id"]: f for f in build_catalog()["forms"]}
        english = forms["pvq-rr-en-male"]["items"][27]["text"]
        self.assertEqual(english, "It is important to him to take risks that make life exciting.")
        korean = forms["pvq-rr-ko-male-2014"]["items"][3]["text"]
        self.assertTrue(korean.endswith("중요하다.."))

    def test_checked_in_catalog_is_reproducible(self):
        path = ROOT / "data/processed/assessments/pvq_rr.json"
        self.assertEqual(json.loads(path.read_text()), build_catalog())


if __name__ == "__main__":
    unittest.main()
