"""Offline adapter: compile the same C++ expander used by IOC startup."""
import atexit
import functools
import os
from pathlib import Path
import subprocess
import tempfile
import yaml

ROOT = Path(__file__).resolve().parents[1]


@functools.lru_cache(maxsize=1)
def executable():
    tmp = tempfile.TemporaryDirectory(prefix="ecmccfg-native-profile-")
    atexit.register(tmp.cleanup)
    exe = Path(tmp.name) / "expand"
    subprocess.run([os.environ.get("CXX", "g++"), "-std=c++11",
                    "-I" + str(ROOT / "src"),
                    str(ROOT / "tests/native_profile_expand.cpp"),
                    "-o", str(exe)], check=True)
    return exe


def expand_native(document, env, directory=None):
    # Preserve block mappings; indent sequences beneath their key for C++.
    class Dumper(yaml.SafeDumper):
        def increase_indent(self, flow=False, indentless=False):
            return super().increase_indent(flow, False)
    source = yaml.dump(document, Dumper=Dumper, sort_keys=False, width=100000)
    result = subprocess.run([str(executable()), str(directory or ROOT / "scripts")],
                            input=source, text=True, capture_output=True,
                            env={str(k): str(v) for k, v in env.items()})
    if result.returncode:
        raise ValueError(result.stderr.strip())
    return yaml.safe_load(result.stdout)
