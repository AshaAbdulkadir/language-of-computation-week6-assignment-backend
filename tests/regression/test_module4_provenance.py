"""T02: the copied Module 4 files are byte-identical to commit 57ff921.

module4/SHA256SUMS was generated from files extracted with
"git show 57ff921:<path>" and cross-checked against the Module 4 working tree.
The Module 4 regression suite itself (T01) runs separately and unchanged:
    pytest -c module4/pytest.ini
"""

import hashlib
from pathlib import Path

MODULE4 = Path(__file__).resolve().parents[2] / "module4"
NOT_FROM_MODULE4 = {"SHA256SUMS", "PROVENANCE.md"}


def recorded_sums():
    sums = {}
    for line in (MODULE4 / "SHA256SUMS").read_text(encoding="utf-8").splitlines():
        digest, path = line.split(None, 1)
        sums[path.strip()] = digest
    return sums


def test_every_copied_file_matches_its_recorded_sha256():
    for path, digest in recorded_sums().items():
        assert hashlib.sha256((MODULE4 / path).read_bytes()).hexdigest() == digest, path


def test_no_unrecorded_files_in_module4():
    present = {
        p.relative_to(MODULE4).as_posix()
        for p in MODULE4.rglob("*")
        if p.is_file() and "__pycache__" not in p.parts
    }
    assert present - NOT_FROM_MODULE4 == set(recorded_sums())


def test_books_csv_is_the_original_dataset():
    assert recorded_sums()["books.csv"] == "4d21d0e0433128657c752e3a3d0405ac0ec11675d6c70c64cb0abf4ab1acb76a"
