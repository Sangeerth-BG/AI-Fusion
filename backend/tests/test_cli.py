"""Administrator input failures must never print entered passwords."""
from uuid import uuid4

import pytest

from app import cli


@pytest.mark.parametrize("invalid_password", ["short-token", "long-canary-" * 12])
def test_admin_password_length_retries_without_disclosure(monkeypatch, capsys, invalid_password):
    valid_password = "test-only-valid-passphrase"
    answers = iter([invalid_password, invalid_password, valid_password, valid_password])
    monkeypatch.setattr(cli, "getpass", lambda prompt: next(answers))

    details = cli.prompt_admin_details("admin", "admin@example.com", "Test Admin", uuid4())

    assert details.password == valid_password
    output = capsys.readouterr()
    assert "Invalid password" in output.out
    for secret in (invalid_password, valid_password):
        assert secret not in output.out + output.err


def test_admin_password_mismatch_retries_without_disclosure(monkeypatch, capsys):
    valid_password = "test-only-valid-passphrase"
    mismatch = "different-test-passphrase"
    answers = iter([valid_password, mismatch, valid_password, valid_password])
    monkeypatch.setattr(cli, "getpass", lambda prompt: next(answers))

    details = cli.prompt_admin_details("admin", "admin@example.com", "Test Admin", uuid4())

    assert details.password == valid_password
    output = capsys.readouterr()
    assert "Passwords do not match" in output.out
    assert valid_password not in output.out + output.err
    assert mismatch not in output.out + output.err


def test_invalid_admin_identity_exits_without_password(monkeypatch, capsys):
    password = "test-only-valid-passphrase"
    monkeypatch.setattr(cli, "getpass", lambda prompt: password)

    with pytest.raises(SystemExit) as caught:
        cli.prompt_admin_details("admin", "invalid-email", "Test Admin", uuid4())

    assert "email" in str(caught.value)
    output = capsys.readouterr()
    assert password not in str(caught.value) + output.out + output.err
