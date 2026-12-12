from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[1]
OPTIONAL_IMPORT_CHECK = r"""
import builtins
import json
import os
import sys
import threading
from http.server import ThreadingHTTPServer
from urllib.request import urlopen

os.environ["PYTHON_DOTENV_DISABLED"] = "1"
blocked = {"torch", "matplotlib", "stable_baselines3", "torch_geometric"}
original_import = builtins.__import__

def guarded_import(name, globals=None, locals=None, fromlist=(), level=0):
    if name.split(".", 1)[0] in blocked:
        raise ModuleNotFoundError(f"optional runtime dependency blocked: {name}")
    return original_import(name, globals, locals, fromlist, level)

builtins.__import__ = guarded_import

from src.control import MPCSolverConfig
from src.evaluation.controller_registry import CONTROLLER_REGISTRY
from src.forecasting.baselines import load_tree_baseline_results
from src.dashboard.api import APIRequestHandler
from src.assistant.mcp_server import get_meta_selector_results

assert MPCSolverConfig
assert "price_aware_continuous" in CONTROLLER_REGISTRY
assert load_tree_baseline_results() is not None

server = ThreadingHTTPServer(("127.0.0.1", 0), APIRequestHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    with urlopen(f"http://127.0.0.1:{server.server_port}/api/meta-selector/results", timeout=10) as response:
        payload = json.loads(response.read())
        assert response.status == 200
finally:
    server.shutdown()
    thread.join(timeout=10)
    server.server_close()

assert payload["status"] == "success"
assert payload["data"]["experiment"]["heldout_episodes"] == 40
mcp_result = get_meta_selector_results()
assert mcp_result["status"] == "success"
assert mcp_result["data"]["experiment"]["heldout_episodes"] == 40
assert not any(name.split(".", 1)[0] in blocked for name in sys.modules)
"""


def test_hosted_meta_selector_imports_without_optional_ml_packages():
    result = subprocess.run(
        [sys.executable, "-c", OPTIONAL_IMPORT_CHECK],
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert result.returncode == 0, f"{result.stdout}\n{result.stderr}"
