"""Install the Second Read skills and run their offline example."""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SKILLS = ("check-claim", "trace-provenance", "risk-inversion", "second-read")
EXAMPLES = ("case.json", "a.json", "b.json", "c.json")
DEEP_TECH_EXAMPLES = ("deep-tech.json", "deep-tech-answer.json")
PRE_SEED_EXAMPLES = ("pre-seed.json", "pre-seed-answer.json")


def install(destination):
    dest = destination.resolve()
    files = {Path(name, "SKILL.md"): ROOT / "skills" / name / "SKILL.md" for name in SKILLS}
    script = Path("second-read/scripts/review.py")
    files[script] = ROOT / "skills" / script
    for name in ("deep-tech.md", "pre-seed.md", "round.md", "sectors.md"):
        guide = Path("second-read/references", name)
        files[guide] = ROOT / "skills" / guide
    files[Path("second-read/LICENSE")] = ROOT / "LICENSE"
    for name in EXAMPLES + DEEP_TECH_EXAMPLES + PRE_SEED_EXAMPLES:
        files[Path("second-read/examples", name)] = ROOT / "examples" / name

    # Check every destination before writing. Never replace a local edit.
    pending = {}
    for relative, source in files.items():
        target = dest / relative
        if target.resolve() != target:
            raise ValueError(f"Linked destination, leaving it alone: {target}")
        for parent in relative.parents:
            folder = dest / parent
            if folder.exists() and not folder.is_dir():
                raise ValueError(f"Expected a directory: {folder}")
        data = source.read_bytes()
        if target.exists():
            if not target.is_file() or target.read_bytes() != data:
                raise ValueError(f"Different file already exists: {target}")
        else:
            pending[target] = data
    for target, data in pending.items():
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("xb") as out:
            out.write(data)

    print(f"Installed {', '.join(SKILLS)} in {dest} ({len(pending)} new files)", flush=True)
    examples = dest / "second-read" / "examples"
    for case in (EXAMPLES, DEEP_TECH_EXAMPLES, PRE_SEED_EXAMPLES):
        subprocess.run([sys.executable, "-I", dest / script, *(examples / n for n in case)],
                       check=True)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path, help="skills directory for your assistant")
    args = parser.parse_args()
    try:
        install(args.destination.expanduser())
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"{error}\n")
