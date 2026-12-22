"""Score the stress test 2b runs with stress test 2's scoring script.

Usage: python stress2b/grade_stress2b.py
"""
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "stress2"))

import grade_stress  # noqa: E402

grade_stress.RESULTS = HERE / "results"
grade_stress.main()
