"""Record the output of r2rtf for the tests that compare rtflite with it.

The R code is in comments of the tests, and its output is in `tests/__r_snapshots__/`.
After a change of R code, or for a new version of r2rtf, record all snapshots and the
version of r2rtf in the manifest with:

    python -m tests.r_snapshots

This needs R with the package r2rtf.
"""

import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from pytest_r_snapshot.chunks import parse_r_chunks
from pytest_r_snapshot.runner import SubprocessRRunner

TESTS = Path(__file__).parent
SNAPSHOTS = TESTS / "__r_snapshots__"
MANIFEST = SNAPSHOTS / "manifest.json"

_VERSIONS = """
r2rtf <- packageDescription("r2rtf")
commit <- if (is.null(r2rtf$RemoteSha)) "" else r2rtf$RemoteSha
cat(r2rtf$Version, commit, as.character(getRversion()), sep = "\\n")
"""


def get_r_code() -> dict[str, str]:
    """Get the R code of each snapshot, for example "test_row/rtf_cell"."""
    return {
        f"{path.stem}/{label}": chunk.code
        for path in sorted(TESTS.glob("test_*.py"))
        for label, chunk in parse_r_chunks(path).items()
    }


def get_hash(code: str) -> str:
    return hashlib.sha256(code.encode()).hexdigest()[:16]


def find_snapshots() -> dict[str, Path]:
    """Get the file of each snapshot."""
    return {
        f"{path.parent.name}/{path.stem}": path
        for path in sorted(SNAPSHOTS.glob("*/*"))
    }


def main() -> None:
    code = get_r_code()
    files = find_snapshots()
    for name in files.keys() - code.keys():
        files[name].unlink()

    def record(name: str) -> None:
        path = files.get(name, SNAPSHOTS / f"{name}.rtf")
        path.parent.mkdir(exist_ok=True)
        path.write_text(runner.run(code[name]), encoding="utf-8", newline="\n")

    runner = SubprocessRRunner(rscript="Rscript", cwd=TESTS.parent, timeout=300)
    with ThreadPoolExecutor() as executor:
        list(executor.map(record, code))

    version, commit, r_version = subprocess.run(
        ["Rscript", "-e", _VERSIONS], capture_output=True, text=True, check=True
    ).stdout.splitlines()
    manifest = {
        "r2rtf": version,
        "r2rtf_commit": commit or None,
        "R": r_version,
        "r_code": {name: get_hash(code[name]) for name in sorted(code)},
    }
    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(f"Recorded {len(code)} snapshots with r2rtf {version}")


if __name__ == "__main__":
    main()
