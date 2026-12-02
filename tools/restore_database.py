"""Restore a custom-format backup into a new PostgreSQL database."""

import argparse
import subprocess
import sys

import psycopg

from tools.database_backup import restore_to_new_database


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", required=True, help="Verified .dump archive")
    parser.add_argument(
        "--target-db",
        required=True,
        help="New database name; existing and configured live databases are refused.",
    )
    args = parser.parse_args(argv)
    try:
        target_database, schema_version = restore_to_new_database(
            args.archive, args.target_db
        )
    except (
        OSError,
        RuntimeError,
        ValueError,
        psycopg.Error,
        subprocess.CalledProcessError,
    ) as error:
        print(f"Restore failed: {error}", file=sys.stderr)
        return 1
    print(
        f"Restore verified in database {target_database!r}; "
        f"schema version {schema_version}."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
