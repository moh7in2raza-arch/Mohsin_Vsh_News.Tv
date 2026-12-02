"""Create and verify a custom-format PostgreSQL backup."""

import argparse
import sys

from tools.database_backup import create_database_backup


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        help="Backup destination (.dump); defaults to LocalAppData/VSH ERP/database-backups.",
    )
    args = parser.parse_args(argv)
    try:
        output_path = create_database_backup(args.output)
    except (OSError, RuntimeError, ValueError) as error:
        print(f"Backup failed: {error}", file=sys.stderr)
        return 1
    print(f"Verified backup created: {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
