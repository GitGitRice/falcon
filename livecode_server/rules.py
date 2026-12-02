"""Our copy: the rules a run request must pass before Falcon writes a file or starts a container.

Plan: CS/MAP.md, slice 2, "Decisions of the plan session "Falcon: file names, limits, and who may call it"".
Plan tests R1, R2 (CS/site/tests/falcon/runner.test.mjs).

Callers (the build wires them): Kernel.execute calls check_exec_message first, before save_file and before
start_container. server.py turns RunRefused into its answer:
  /exec      -> HTTP 400, text/plain, the reason
  /livecode  -> {"msgtype": "error", "error": <the reason>}, then the socket closes
"""
from .msgtypes import ExecMessage


class RunRefused(Exception):
    """A run request breaks a rule. str(error) is the reason, in English, for the answer."""


def plain_filename(name: str) -> str:
    """Return `name` when it is a plain file name: not empty, not "." or "..", no "/", no "\\", no NUL. Else raise RunRefused."""
    if not isinstance(name, str) or name in ("", ".", "..") or any(c in name for c in "/\\\0"):
        raise RunRefused(f"not a plain file name: {name!r}")
    return name


def check_exec_message(msg: ExecMessage) -> None:
    """Raise RunRefused when `command` or `env` is non-empty, when code_filename is given (not None) and not plain,
    or when an entry of `files` has no "filename" or a name that is not plain. `command: null` and `env: {}`
    (what livecode.js sends) pass."""
    if msg.command:
        raise RunRefused("a run request must not set command")
    if msg.env:
        raise RunRefused("a run request must not set env")
    if msg.code_filename is not None:
        plain_filename(msg.code_filename)
    for entry in msg.files:
        if not isinstance(entry, dict) or "filename" not in entry:
            raise RunRefused("each entry of files needs a filename")
        plain_filename(entry["filename"])
