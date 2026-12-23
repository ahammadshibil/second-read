"""Keep the original repo-root CLI available."""

import runpy
from pathlib import Path

if __name__ == "__main__":
    script = Path(__file__).parent / "skills" / "second-read" / "scripts" / "review.py"
    runpy.run_path(str(script), run_name="__main__")
