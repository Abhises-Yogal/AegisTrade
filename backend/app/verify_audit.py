"""Command-line integrity check:  python -m app.verify_audit   (exit code 1 if tampered)."""

import sys

from .audit import run_integrity_check
from .db import SessionLocal


def main() -> int:
    with SessionLocal() as db:
        result = run_integrity_check(db)
    if result.ok:
        print(f"audit chain OK: {result.rows_checked} entries verified, head id {result.head_id}")
        return 0
    print(f"audit chain BROKEN at entry id {result.first_bad_id}: {result.detail}")
    return 1


if __name__ == "__main__":
    sys.exit(main())
