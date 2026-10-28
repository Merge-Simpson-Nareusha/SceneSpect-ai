import json
import tempfile
import unittest
from pathlib import Path

from artifact_store import ArtifactStore


class ArtifactStoreTests(unittest.TestCase):
    def test_archives_input_and_serializes_outputs_under_run_root(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp)
            source = tmp_path / "clip.bin"
            source.write_bytes(b"input")
            store = ArtifactStore(tmp_path / "run")

            archived_input = store.save_input(source)
            output = store.save_json("predictions.json", {"score": 0.75})
            metadata = store.save_json("run_metadata.json", {"seed": 42})

            self.assertEqual(archived_input.read_bytes(), b"input")
            self.assertEqual(output, (tmp_path / "run" / "predictions.json").resolve())
            self.assertEqual(metadata, (tmp_path / "run" / "run_metadata.json").resolve())
            self.assertEqual(
                json.loads(output.read_text(encoding="utf-8")),
                {"score": 0.75},
            )

    def test_rejects_output_path_escape(self):
        with tempfile.TemporaryDirectory() as tmp:
            store = ArtifactStore(Path(tmp) / "run")

            with self.assertRaises(ValueError):
                store.save_json("../outside.json", {})


if __name__ == "__main__":
    unittest.main()
