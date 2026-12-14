"""Verify the candidate archive and all metadata, benchmark and figure-source tables."""

import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def verify(root):
    lines = (root / "release/SHA256SUMS").read_text(encoding="utf-8").splitlines()
    targets = {"管道工况数据集.zip", "metadata/manifest.csv", "metadata/split.csv"}
    entries = {}
    for line in lines:
        digest, name = line.split("  ", 1)
        path = (root / name).resolve()
        if not path.is_relative_to(root) or name in entries:
            raise ValueError(f"Invalid checksum entry: {name}")
        entries[name] = digest
    if not targets <= entries.keys():
        raise ValueError("Missing required checksum entries")
    for name, digest in entries.items():
        with (root / name).open("rb") as f:
            if hashlib.file_digest(f, "sha256").hexdigest() != digest:
                raise ValueError(f"SHA-256 mismatch: {name}")
    print(f"Verified {len(entries)} files against release/SHA256SUMS.")


if __name__ == "__main__":
    verify(ROOT)
