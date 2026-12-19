#!/usr/bin/env python3
# SPDX-License-Identifier: AGPL-3.0-only
"""kapa_exam layout shim: run byte-unchanged shared/tools/ci_tests_supervise.py with second/ as the root.

See shared/tools/exam_layout.py. Usage is unchanged from the old repository, run from second/.
"""

import importlib.util as _util
from pathlib import Path as _Path
import sys

_spec = _util.spec_from_file_location(
    "kapa_exam_layout",
    _Path(__file__).resolve().parents[2] / "shared" / "tools" / "exam_layout.py",
)
_layout = _util.module_from_spec(_spec)
_spec.loader.exec_module(_layout)
_layout.adopt(globals(), "ci_tests_supervise.py")

if __name__ == "__main__":
    sys.exit(globals()["main"]())  # Installed by _layout.adopt above.
