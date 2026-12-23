"""Vercel build step: bring the database up to date (ADR-074).

Runs only for production deployments, so a preview build never migrates the live database.
"""

from __future__ import annotations

import os
import subprocess
import sys

STEPS = (
    ("alembic", "upgrade", "head"),
    ("app.cli", "sync-rbac"),
    ("app.cli", "bootstrap-admin"),  # no-op unless ADMIN_BOOTSTRAP_* are set
    ("app.cli", "bootstrap-demo"),  # no-op unless DEMO_SEED=true
)


def main() -> int:
    if os.environ.get("VERCEL_ENV", "production") != "production":
        print("vercel-build: not a production deployment, database left alone")
        return 0
    for step in STEPS:
        if subprocess.call([sys.executable, "-m", *step]) != 0:  # noqa: S603 - fixed commands
            print(f"vercel-build: '{' '.join(step)}' failed", file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
