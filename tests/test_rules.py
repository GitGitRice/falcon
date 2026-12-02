"""Unit tests for livecode_server/rules.py (our copy; build session of slice 2, plan change "Falcon").

Run: .venv/bin/python -m pytest tests/test_rules.py
"""
import pytest

from livecode_server.msgtypes import ExecMessage
from livecode_server.rules import RunRefused, check_exec_message, plain_filename


def message(**fields):
    return ExecMessage({"runtime": "java", "code": "class Main {}", **fields})


@pytest.mark.parametrize("name", ["Main.java", "MainTest.java", "stdin", "a..b", ".hidden"])
def test_plain_names_pass(name):
    assert plain_filename(name) == name


@pytest.mark.parametrize("name", ["", ".", "..", "../x", "/tmp/x", "a/b", "a\\b", "a\0b", None, 7])
def test_other_names_are_refused(name):
    with pytest.raises(RunRefused):
        plain_filename(name)


def test_what_livecode_js_and_the_lms_send_passes():
    check_exec_message(message(command=None, env={}, files=[]))
    check_exec_message(message(files=[{"filename": "stdin", "contents": "3"}]))
    check_exec_message(message(files=[{"filename": "MainTest.java", "contents": ""}]))
    check_exec_message(message(command=[], env=None))


@pytest.mark.parametrize("fields", [
    {"command": ["/bin/sh"]},
    {"env": {"A": "1"}},
    {"code_filename": ""},
    {"code_filename": "../Main.java"},
    {"files": [{"contents": "no name"}]},
    {"files": ["stdin"]},
    {"files": [{"filename": "stdin", "contents": ""}, {"filename": "x/y", "contents": ""}]},
])
def test_breaking_requests_are_refused(fields):
    with pytest.raises(RunRefused):
        check_exec_message(message(**fields))
