# SPDX-License-Identifier: AGPL-3.0-only
"""Keep the public next writer independent of historical lock files."""

import hashlib
from pathlib import Path
import unittest

PUBLISHING = Path(__file__).resolve().parents[1] / "publishing"


class NextWriterTests(unittest.TestCase):
    def test_public_writer_has_only_direct_pins(self):
        path = PUBLISHING / "hf-exam/requirements-next.txt"
        pins = [
            line.strip()
            for line in path.read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.lstrip().startswith("#")
        ]
        self.assertCountEqual(pins, ["pyarrow==26.0.1", "PyYAML==6.0.5"])

    def test_historical_writer_lock(self):
        # Writer at 6d9516f, after the dependency updates since migration.
        path = PUBLISHING / "hf-exam/requirements.txt"
        self.assertEqual(
            hashlib.sha256(path.read_bytes()).hexdigest(),
            "b26ddb7f183c79baf0390cb649cac4d4daa2346140e52af5b2e1b4dad6f58b90",
        )

    def test_frozen_statistics_locks(self):
        for release in ("release-v2", "release-v3"):
            with self.subTest(release=release):
                path = PUBLISHING / "topic-stats" / release / "requirements.txt"
                self.assertEqual(
                    hashlib.sha256(path.read_bytes()).hexdigest(),
                    "0f53f66c64af2a3eafd35c242e7ab9798f81025eaa1071b05fac61000c8edcb5",
                )
