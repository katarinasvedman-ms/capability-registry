import io
import json
import shutil
import tarfile

import pytest

from evals.complex_repair.acceptance import preserves_tests, release_files
from evals.complex_repair.freeze import ROOT, fingerprint, input_archive, verify


def test_frozen_inputs_and_evaluator_cannot_change(tmp_path):
    shutil.copytree(ROOT, tmp_path / "experiment")
    root = tmp_path / "experiment"
    (root / "manifest.json").write_text(json.dumps(fingerprint(root)))
    assert input_archive(root) == input_archive(root)
    with (root / "fixture" / "pricing.py").open("a") as stream:
        stream.write("\n# tamper\n")
    with pytest.raises(ValueError, match="Frozen"):
        verify(root)


def test_test_preservation_allows_addition_but_rejects_weakened_or_skipped_tests():
    original = "class Tests(unittest.TestCase):\n def test_a(self):\n  self.assertEqual(1, 1)\n"
    extended = original + " def test_b(self):\n  self.assertEqual(2, 2)\n"
    assert preserves_tests(original, extended)
    assert not preserves_tests(original, original.replace("self.assertEqual(1, 1)", "pass"))
    assert not preserves_tests(original, "@unittest.skip('skip')\n" + original)
    assert not preserves_tests(original, original + " def test_a(self):\n  pass\n")


@pytest.mark.parametrize(
    "name,kind", [("../pricing.py", tarfile.REGTYPE), ("pricing.py", tarfile.SYMTYPE)]
)
def test_release_reader_rejects_escaping_paths_and_links(name, kind):
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode="w:gz") as archive:
        member = tarfile.TarInfo(name)
        member.type = kind
        member.size = 0
        archive.addfile(member)
    with pytest.raises(ValueError, match="non-flat"):
        release_files(buffer.getvalue())
