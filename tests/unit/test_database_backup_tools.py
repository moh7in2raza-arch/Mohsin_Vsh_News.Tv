import subprocess
from pathlib import Path

import pytest

from tools.database_backup import (
    create_database_backup,
    restore_to_new_database,
)

_SETTINGS = {
    "DB_HOST": "127.0.0.1",
    "DB_PORT": "5432",
    "DB_NAME": "erp_office",
    "DB_USER": "erp_user",
    "DB_PASSWORD": "test-password",
}


def test_backup_creates_custom_archive_and_verifies_it(tmp_path):
    output = tmp_path / "backups" / "verified.dump"
    commands = []

    def run(command, **kwargs):
        commands.append((command, kwargs))
        if command[0] == "pg_dump":
            Path(command[command.index("--file") + 1]).write_bytes(b"custom dump")
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    result = create_database_backup(
        output,
        environ=_SETTINGS,
        runner=run,
        which=lambda tool: tool,
    )

    assert result == output.resolve()
    assert output.read_bytes() == b"custom dump"
    assert commands[0][0][1] == "--no-password"
    assert commands[0][0][2] == "--format=custom"
    assert commands[0][1]["env"]["PGPASSWORD"] == "test-password"
    assert commands[1][0][1] == "--list"


def test_backup_removes_partial_output_when_archive_verification_fails(tmp_path):
    output = tmp_path / "partial.dump"

    def run(command, **kwargs):
        if command[0] == "pg_dump":
            output.write_bytes(b"partial")
            return subprocess.CompletedProcess(command, 0, stdout="", stderr="")
        raise subprocess.CalledProcessError(
            1, command, stderr="invalid archive"
        )

    with pytest.raises(RuntimeError, match="invalid archive"):
        create_database_backup(
            output,
            environ=_SETTINGS,
            runner=run,
            which=lambda tool: tool,
        )

    assert not output.exists()


class _QueryResult:
    def __init__(self, value):
        self._value = value

    def fetchone(self):
        return None if self._value is None else (self._value,)


class _FakeConnection:
    def __init__(self, database_exists=False, schema_version=22):
        self.database_exists = database_exists
        self.schema_version = schema_version
        self.statements = []

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, statement, params=None):
        self.statements.append((statement, params))
        statement_text = str(statement)
        if "pg_database" in statement_text:
            return _QueryResult(1 if self.database_exists else None)
        if "schema_version" in statement_text:
            return _QueryResult(self.schema_version)
        return _QueryResult(None)


def test_restore_creates_only_a_new_database_and_runs_integrity_validation(
    tmp_path,
):
    archive = tmp_path / "backup.dump"
    archive.write_bytes(b"verified archive")
    maintenance = _FakeConnection()
    restored = _FakeConnection(schema_version=22)
    connections = []
    commands = []

    def connect(**kwargs):
        connections.append(kwargs)
        return maintenance if kwargs["dbname"] == "postgres" else restored

    def run(command, **kwargs):
        commands.append((command, kwargs))
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    result = restore_to_new_database(
        archive,
        "erp_restore_test",
        environ=_SETTINGS,
        runner=run,
        which=lambda tool: tool,
        connect=connect,
    )

    assert result == ("erp_restore_test", 22)
    assert any("CREATE DATABASE" in str(statement) for statement, _ in maintenance.statements)
    restore_command = next(
        command for command, _ in commands if "--exit-on-error" in command
    )
    assert "--no-owner" in restore_command
    assert "--no-acl" in restore_command
    assert "--clean" not in restore_command
    validation = next(
        (command, kwargs)
        for command, kwargs in commands
        if "tools.validate_live_db" in command
    )
    assert validation[1]["env"]["DB_NAME"] == "erp_restore_test"


def test_restore_refuses_live_or_existing_target_without_dropping_data(
    tmp_path,
):
    archive = tmp_path / "backup.dump"
    archive.write_bytes(b"verified archive")
    commands = []
    connection_calls = []

    def run(command, **kwargs):
        commands.append(command)
        return subprocess.CompletedProcess(command, 0, stdout="", stderr="")

    def connect(**kwargs):
        connection_calls.append(kwargs)
        return _FakeConnection(database_exists=True)

    with pytest.raises(ValueError, match="configured live database"):
        restore_to_new_database(
            archive,
            "erp_office",
            environ=_SETTINGS,
            runner=run,
            which=lambda tool: tool,
            connect=connect,
        )
    assert connection_calls == []

    with pytest.raises(FileExistsError, match="already exists"):
        restore_to_new_database(
            archive,
            "existing_target",
            environ=_SETTINGS,
            runner=run,
            which=lambda tool: tool,
            connect=connect,
        )
    assert not any("--exit-on-error" in command for command in commands)


def test_restore_rejects_unsafe_database_identifiers(tmp_path):
    archive = tmp_path / "backup.dump"
    archive.write_bytes(b"verified archive")
    commands = []

    with pytest.raises(ValueError, match="Target database"):
        restore_to_new_database(
            archive,
            "target; DROP DATABASE erp_office",
            environ=_SETTINGS,
            runner=lambda command, **kwargs: commands.append(command),
            which=lambda tool: tool,
            connect=lambda **kwargs: pytest.fail("Unsafe name reached PostgreSQL."),
        )

    assert commands == []
