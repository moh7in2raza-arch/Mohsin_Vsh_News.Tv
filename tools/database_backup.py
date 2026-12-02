"""Safe PostgreSQL custom-format backup and new-database restore helpers."""

import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from typing import Callable

import psycopg
from dotenv import find_dotenv, load_dotenv
from psycopg import sql

_DATABASE_NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]{0,62}$")
_REQUIRED_SETTINGS = (
    "DB_HOST",
    "DB_PORT",
    "DB_NAME",
    "DB_USER",
    "DB_PASSWORD",
)


def _database_settings(environ: dict[str, str] | None = None) -> dict[str, str]:
    if environ is None:
        load_dotenv(find_dotenv(usecwd=True))
        environ = os.environ
    missing = [key for key in _REQUIRED_SETTINGS if not environ.get(key)]
    if missing:
        raise RuntimeError(
            "Missing database settings: " + ", ".join(missing)
        )
    return {key: environ[key] for key in _REQUIRED_SETTINGS}


def _process_environment(settings: dict[str, str]) -> dict[str, str]:
    environment = os.environ.copy()
    environment["PGPASSWORD"] = settings["DB_PASSWORD"]
    environment.setdefault("PGCONNECT_TIMEOUT", "15")
    return environment


def _backup_directory(environ: dict[str, str] | None = None) -> Path:
    if environ is None:
        environ = os.environ
    local_app_data = environ.get("LOCALAPPDATA")
    root = (
        Path(local_app_data)
        if local_app_data
        else Path.home() / "AppData" / "Local"
    )
    return root / "VSH ERP" / "database-backups"


def create_database_backup(
    destination: str | Path | None = None,
    *,
    environ: dict[str, str] | None = None,
    runner: Callable = subprocess.run,
    which: Callable = shutil.which,
) -> Path:
    settings = _database_settings(environ)
    pg_dump = which("pg_dump")
    pg_restore = which("pg_restore")
    if pg_dump is None or pg_restore is None:
        raise RuntimeError("Both pg_dump and pg_restore are required.")

    if destination is None:
        backup_dir = _backup_directory(environ)
        filename = (
            f'{settings["DB_NAME"]}_'
            f'{datetime.now().strftime("%Y%m%d_%H%M%S_%f")}.dump'
        )
        output_path = backup_dir / filename
    else:
        output_path = Path(destination).expanduser().resolve()
    if output_path.suffix.casefold() != ".dump":
        raise ValueError("PostgreSQL backups must use the .dump extension.")
    if output_path.exists():
        raise FileExistsError(f"Backup already exists: {output_path}")
    output_path.parent.mkdir(parents=True, exist_ok=True)

    environment = _process_environment(settings)
    created_by_this_call = False
    try:
        runner(
            [
                pg_dump,
                "--no-password",
                "--format=custom",
                "--host", settings["DB_HOST"],
                "--port", settings["DB_PORT"],
                "--username", settings["DB_USER"],
                "--dbname", settings["DB_NAME"],
                "--file", str(output_path),
            ],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
            timeout=1800,
        )
        created_by_this_call = output_path.is_file()
        if not created_by_this_call or output_path.stat().st_size == 0:
            raise RuntimeError("pg_dump did not create a non-empty backup.")
        runner(
            [pg_restore, "--list", str(output_path)],
            check=True,
            capture_output=True,
            text=True,
            env=environment,
            timeout=300,
        )
    except (OSError, subprocess.CalledProcessError, RuntimeError) as error:
        if created_by_this_call or output_path.exists():
            output_path.unlink(missing_ok=True)
        details = (
            error.stderr.strip()
            if isinstance(error, subprocess.CalledProcessError)
            and error.stderr
            else str(error)
        )
        raise RuntimeError(
            f"Database backup failed verification: {details}"
        ) from error
    return output_path


def _validate_target_database(target_database: str, source_database: str) -> None:
    if not isinstance(target_database, str) or not _DATABASE_NAME.fullmatch(
        target_database
    ):
        raise ValueError(
            "Target database must start with a letter or underscore and contain "
            "only letters, digits, or underscores."
        )
    if target_database == source_database:
        raise ValueError(
            "Restore target must be a new database, not the configured live database."
        )


def restore_to_new_database(
    archive_path: str | Path,
    target_database: str,
    *,
    environ: dict[str, str] | None = None,
    runner: Callable = subprocess.run,
    which: Callable = shutil.which,
    connect: Callable = psycopg.connect,
) -> tuple[str, int]:
    settings = _database_settings(environ)
    _validate_target_database(target_database, settings["DB_NAME"])
    archive = Path(archive_path).expanduser().resolve()
    if not archive.is_file():
        raise FileNotFoundError(f"Backup archive not found: {archive}")
    pg_restore = which("pg_restore")
    if pg_restore is None:
        raise RuntimeError("pg_restore is required.")

    environment = _process_environment(settings)
    runner(
        [pg_restore, "--list", str(archive)],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
        timeout=300,
    )

    connection_settings = {
        "host": settings["DB_HOST"],
        "port": settings["DB_PORT"],
        "user": settings["DB_USER"],
        "password": settings["DB_PASSWORD"],
    }
    with connect(
        **connection_settings,
        dbname="postgres",
        autocommit=True,
    ) as maintenance:
        exists = maintenance.execute(
            "SELECT 1 FROM pg_database WHERE datname = %s",
            (target_database,),
        ).fetchone()
        if exists is not None:
            raise FileExistsError(
                f"Restore target database already exists: {target_database}"
            )
        maintenance.execute(
            sql.SQL("CREATE DATABASE {}").format(
                sql.Identifier(target_database)
            )
        )

    runner(
        [
            pg_restore,
            "--no-password",
            "--exit-on-error",
            "--no-owner",
            "--no-acl",
            "--host", settings["DB_HOST"],
            "--port", settings["DB_PORT"],
            "--username", settings["DB_USER"],
            "--dbname", target_database,
            str(archive),
        ],
        check=True,
        capture_output=True,
        text=True,
        env=environment,
        timeout=3600,
    )

    with connect(
        **connection_settings,
        dbname=target_database,
        autocommit=True,
    ) as restored:
        schema_version = restored.execute(
            "SELECT COALESCE(MAX(version), 0) FROM schema_version"
        ).fetchone()[0]
    if schema_version < 20:
        raise RuntimeError(
            f"Restored database has unsupported schema version {schema_version}."
        )

    validation_environment = environment.copy()
    validation_environment["DB_NAME"] = target_database
    runner(
        [sys.executable, "-m", "tools.validate_live_db"],
        check=True,
        capture_output=True,
        text=True,
        env=validation_environment,
        timeout=600,
    )
    return target_database, schema_version
