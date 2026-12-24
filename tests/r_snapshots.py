"""Record the output of r2rtf for the tests that compare rtflite with it.

The R code is in comments of the tests, and its output is in `tests/__r_snapshots__/`.
After a change of R code, or for a new version of r2rtf, record all snapshots and the
version of r2rtf in the manifest with:

    python -m tests.r_snapshots

This needs R with the version of r2rtf in the manifest, or a later one. This command
installs the version of the manifest:

    Rscript -e 'remotes::install_github("REPOSITORY@COMMIT")'

If r2rtf was installed from a local directory, set the environment variables
`R2RTF_REPOSITORY`, for example to `elong0527/r2rtf`, and `R2RTF_COMMIT`.
"""

import hashlib
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

from pytest_r_snapshot.chunks import parse_r_chunks
from pytest_r_snapshot.errors import RExecutionError
from pytest_r_snapshot.runner import SubprocessRRunner

TESTS = Path(__file__).parent
SNAPSHOTS = TESTS / "__r_snapshots__"
MANIFEST = SNAPSHOTS / "manifest.json"

_VERSIONS = """
r2rtf <- packageDescription("r2rtf")
source <- if (is.null(r2rtf$RemoteRepo)) {
  c(if (is.null(r2rtf$Repository)) "" else r2rtf$Repository, "")
} else {
  c(paste(r2rtf$RemoteUsername, r2rtf$RemoteRepo, sep = "/"), r2rtf$RemoteSha)
}
cat(r2rtf$Version, source, as.character(getRversion()), sep = "\\n")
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


def get_manifest(versions: str, code: dict[str, str]) -> dict[str, Any]:
    """Describe the version of r2rtf, and the R code of the snapshots."""
    version, repository, commit, r_version = versions.splitlines()
    repository = os.environ.get("R2RTF_REPOSITORY") or repository
    commit = os.environ.get("R2RTF_COMMIT") or commit
    # Released versions have three numbers, for example 1.3.1
    if version.count(".") > 2 and not (repository and commit):
        raise ValueError(
            f"The commit of r2rtf {version} is not known. Install it from GitHub, or "
            "set R2RTF_REPOSITORY and R2RTF_COMMIT"
        )
    return {
        "r2rtf": version,
        "r2rtf_repository": repository or None,
        "r2rtf_commit": commit or None,
        "R": r_version,
        "r_code": {name: get_hash(code[name]) for name in sorted(code)},
    }


def main() -> None:
    code = get_r_code()
    versions = subprocess.run(
        ["Rscript", "-e", _VERSIONS], capture_output=True, text=True, check=True
    ).stdout
    manifest = get_manifest(versions, code)

    files = find_snapshots()
    for name in files.keys() - code.keys():
        files[name].unlink()

    def record(name: str) -> str | None:
        """Write a snapshot, or return the error of the R code."""
        path = files.get(name, SNAPSHOTS / f"{name}.rtf")
        try:
            output = runner.run(code[name])
        except RExecutionError as error:
            del manifest["r_code"][name]
            return f"{name}: {error}"
        path.parent.mkdir(exist_ok=True)
        path.write_text(output, encoding="utf-8", newline="\n")
        return None

    runner = SubprocessRRunner(rscript="Rscript", cwd=TESTS.parent, timeout=300)
    with ThreadPoolExecutor() as executor:
        errors = [error for error in executor.map(record, code) if error]

    MANIFEST.write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    print(
        f"Recorded {len(code) - len(errors)} snapshots with r2rtf {manifest['r2rtf']}"
    )
    if errors:
        sys.exit("\n".join(["The R code of these snapshots failed:", *errors]))


if __name__ == "__main__":
    main()
