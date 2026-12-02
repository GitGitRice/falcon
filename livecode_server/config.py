"""Configuration for livecode.

The config file can be specified using envionment variable
FALCON_CONFIG_FILE.

A sample config file config_sample.yml is provided in the repo.
"""
import os
import yaml

DEFAULT_CONFIG = {
    "runtimes": {
        "python": {
            "image": "fossunited/falcon-python:3.9",
            "command": [],
            "code_filename": "main.py"
        },
        "javascript": {
            "image": "frappedevs/falcon-javascript:latest",
            "command": [],
            "code_filename": "main.js"
        },
        "rust": {
            "image": "fossunited/falcon-rust",
            "command": [],
            "code_filename": "main.rs"
        },
        "golang": {
            "image": "fossunited/falcon-golang",
            "command": [],
            "code_filename": "main.go"
        },
        "c": {
            "image": "fossunited/falcon-c",
            "command": [],
            "code_filename": "main.c"
        },
        "cpp": {
            "image": "fossunited/falcon-cpp",
            "command": [],
            "code_filename": "main.cpp"
        },
        "joy": {
            "image": "falcon-joy",
            "command": ["python", "/opt/start.py"],
            "code_filename": "main.py"
        },
        "python-canvas": {
            "image": "livecode-python-canvas",
            "command": ["python", "/opt/startup.py"],
            "code_filename": "main.py"
        }
    }
}

def read_config():
    config_file = os.getenv("FALCON_CONFIG_FILE")
    if config_file:
        return yaml.safe_load(open(config_file))
    else:
        return {}

CONFIG = read_config()

def _get_runtime(config, name):
    return config.get('runtimes', {}).get(name)

def get_runtime(name):
    return _get_runtime(CONFIG, name) or _get_runtime(DEFAULT_CONFIG, name)

def has_runtime(name):
    return get_runtime(name) is not None


# Our copy: the limits of a run (plan: CS/MAP.md, slice 2, plan session "Falcon: file names, limits, and who may
# call it"; plan tests R4, R5, R8, R9). Values come from the key "limits" of the config file; config.yml holds them.
class Limits:
    """max_output_bytes: Falcon stops the container and sends one write message
         "\\n[Falcon: output cut at <n> bytes]\\n" (file stdout), then the exitstatus.
       max_seconds: Falcon stops the container this long after its start (compile and run) and sends one write
         message "\\n[Falcon: stopped after <n> s]\\n" (file stdout), then the exitstatus.
       max_parallel: at most this many run containers at once; a later request waits in line (no refusal).
       pids_limit: the Docker PidsLimit of a run container."""
    def __init__(self, max_output_bytes: int, max_seconds: int, max_parallel: int, pids_limit: int):
        self.max_output_bytes = max_output_bytes
        self.max_seconds = max_seconds
        self.max_parallel = max_parallel
        self.pids_limit = pids_limit


def get_limits() -> Limits:
    """The limits of the config file. A missing key raises KeyError at start: Falcon never runs without limits."""
    values = CONFIG["limits"]
    return Limits(
        max_output_bytes=int(values["max_output_bytes"]),
        max_seconds=int(values["max_seconds"]),
        max_parallel=int(values["max_parallel"]),
        pids_limit=int(values["pids_limit"]))
