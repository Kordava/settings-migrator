"""Exercise the settings migrator through its command-line entry point."""

from pathlib import Path
import subprocess
import sys

import pytest


PROJECT = Path(__file__).resolve().parents[1]


def run_cli(path):
    """Run the module and capture its output as bytes."""
    return subprocess.run(
        [sys.executable, "-m", "settings_migrator", str(path)],
        cwd=PROJECT,
        capture_output=True,
        timeout=10,
    )


def assert_round_trip(source, migrated, expected):
    """Check canonical output and file preservation through two CLI passes."""
    original = source.read_bytes()
    first = run_cli(source)
    assert first.returncode == 0, first.stderr
    assert first.stdout == expected
    assert first.stderr == b""
    assert source.read_bytes() == original

    migrated.write_bytes(first.stdout)
    second = run_cli(migrated)
    assert second.returncode == 0, second.stderr
    assert second.stdout == first.stdout
    assert second.stderr == b""
    assert migrated.read_bytes() == first.stdout


def test_demo_round_trip(tmp_path):
    """Match the demo output, preserve the source, and emit the same bytes twice."""
    legacy = PROJECT / "examples/legacy.yml"
    expected = (PROJECT / "examples/expected.yml").read_bytes()
    assert_round_trip(legacy, tmp_path / "migrated.yml", expected)


def test_explicit_false_survives_both_passes(tmp_path):
    """Preserve a legacy opt-out when it moves to the nested form."""
    legacy = tmp_path / "opt-out.yml"
    legacy.write_bytes(b"enabled: false\nemail: reader@example.org\n")
    expected = b"notifications:\n  email: reader@example.org\n  enabled: false\n"
    assert_round_trip(legacy, tmp_path / "migrated.yml", expected)


def test_current_form_defaults_missing_enabled(tmp_path):
    """Apply the default to current settings that omit enabled."""
    current = tmp_path / "current.yml"
    current.write_text('notifications: {email: "yes"}\n', encoding="utf-8")

    result = run_cli(current)
    assert result.returncode == 0, result.stderr
    assert result.stdout == b"notifications:\n  email: 'yes'\n  enabled: true\n"


@pytest.mark.parametrize(
    ("content", "message"),
    [
        pytest.param(b"", b"settings mapping", id="empty-document"),
        pytest.param(
            b"email: [unterminated\n",
            b"invalid settings YAML",
            id="unterminated-sequence",
        ),
        pytest.param(
            b"email: first\n---\nemail: second\n",
            b"single document",
            id="multiple-documents",
        ),
        pytest.param(
            b"email: first\nemail: second\n",
            b"Duplicate YAML key",
            id="duplicate-legacy-key",
        ),
        pytest.param(
            b"notifications: {email: x, enabled: false, 'enabled': true}\n",
            b"Duplicate YAML key",
            id="duplicate-nested-key",
        ),
        pytest.param(
            b"notifications: {email: x}\nnotifications: {email: y}\n",
            b"Duplicate YAML key",
            id="duplicate-notifications",
        ),
        pytest.param(
            b"email: x\nnotifications: {email: y}\n",
            b"root must contain only notifications",
            id="mixed-schemas",
        ),
        pytest.param(
            b"email: x\nother: y\n",
            b"only email and optional enabled",
            id="extra-legacy-setting",
        ),
        pytest.param(
            b"notifications: {email: x, other: y}\n",
            b"only email and optional enabled",
            id="extra-nested-setting",
        ),
        pytest.param(b"42: x\n", b"keys must be strings", id="numeric-key"),
        pytest.param(b"<<: {email: x}\n", b"keys must be strings", id="merge-key"),
        pytest.param(
            b"notifications: false\n",
            b"notifications must be a mapping",
            id="notifications-scalar",
        ),
        pytest.param(b"enabled: true\n", b"email must be a non-empty string", id="missing-email"),
        pytest.param(b"email: ''\n", b"email must be a non-empty string", id="empty-email"),
        pytest.param(b"email: true\n", b"email must be a non-empty string", id="boolean-email"),
        pytest.param(
            b"email: x\nenabled: 'false'\n",
            b"enabled must be a YAML boolean",
            id="quoted-boolean",
        ),
        pytest.param(b"email: x\nenabled: 0\n", b"settings YAML", id="numeric-enabled"),
        pytest.param(b"email: x\nenabled: null\n", b"settings YAML", id="null-enabled"),
        pytest.param(
            b"email: x\nenabled: !!bool maybe\n",
            b"Invalid YAML boolean",
            id="invalid-explicit-boolean",
        ),
        pytest.param(b"email: \xff\n", b"cannot read", id="invalid-utf8"),
    ],
)
def test_invalid_input_emits_only_diagnostics(tmp_path, content, message):
    """Reject invalid inputs with a diagnostic and preserve their bytes."""
    source = tmp_path / "invalid.yml"
    source.write_bytes(content)

    result = run_cli(source)
    assert result.returncode != 0
    assert result.stdout == b""
    assert message in result.stderr
    assert b"Traceback" not in result.stderr
    assert source.read_bytes() == content


def test_missing_file_emits_only_diagnostics(tmp_path):
    """Report a missing input path without writing to stdout."""
    source = tmp_path / "missing.yml"

    result = run_cli(source)
    assert result.returncode != 0
    assert result.stdout == b""
    assert b"cannot read" in result.stderr
    assert b"missing.yml" in result.stderr
    assert not source.exists()
