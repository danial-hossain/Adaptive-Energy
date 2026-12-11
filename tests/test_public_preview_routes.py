import os
from pathlib import Path
import re
import subprocess
import sys

from src.dashboard.public_preview import (
    MAX_REQUEST_BYTES,
    MODEL_ACCESS_ROUTES,
    MODEL_CHAT_ROUTES,
    PAGE_ROUTES,
    allowed_api,
    safe_static,
)


ROOT = Path(__file__).resolve().parents[1]
FRONTEND = ROOT / "frontend"
UPLOAD_ID = "a" * 32


def _client_api_routes():
    source = (FRONTEND / "src" / "api" / "client.js").read_text(encoding="utf-8")
    base = re.search(r"const BASE_URL = ['\"]([^'\"]+)['\"]", source).group(1)
    routes = set()

    for match in re.finditer(r"fetchJson\(['\"]([^'\"]+)['\"]", source):
        routes.add(("GET", base + match.group(1).split("?", 1)[0]))

    for match in re.finditer(r"fetch\(`\$\{BASE_URL\}([^`]*)`", source):
        if match.group(1).startswith("${endpoint}"):
            continue
        endpoint = match.group(1).split("?", 1)[0]
        tail = source[match.end():match.end() + 180]
        method = "POST" if re.search(r"method:\s*['\"]POST['\"]", tail) else "GET"
        routes.add((method, base + endpoint))

    for match in re.finditer(r"return `\$\{BASE_URL\}([^`]*)`", source):
        routes.add(("GET", base + match.group(1).split("?", 1)[0]))

    assert base == "/api"
    return routes


def _dataset_api_routes():
    api_source = (FRONTEND / "src" / "api" / "datasets.js").read_text(encoding="utf-8")
    assert "fetch(`/api/datasets${path}`" in api_source
    upload = re.search(r"request\.open\(['\"]POST['\"],\s*['\"]([^'\"]+)['\"]", api_source)
    assert upload is not None
    routes = {("POST", upload.group(1))}

    call_pattern = re.compile(
        r"datasetRequest\(\s*(?:`([^`]*)`|'([^']*)'|\"([^\"]*)\")?"
    )
    for relative in (
        FRONTEND / "src" / "context" / "DataSourceContext.jsx",
        FRONTEND / "src" / "pages" / "MyEnergyData.jsx",
    ):
        source = relative.read_text(encoding="utf-8")
        for match in call_pattern.finditer(source):
            suffix = next((value for value in match.groups() if value is not None), "")
            method_tail = source[match.end():match.end() + 100]
            method = "POST" if re.match(r"\s*,\s*\{\s*method:\s*['\"]POST['\"]", method_tail) else "GET"
            for source_id in ("opsd-DE", "noaa-Dhaka", "nsrdb-Dhaka", UPLOAD_ID):
                endpoint = suffix.replace("${source}", source_id)
                endpoint = endpoint.replace("${id}", UPLOAD_ID).replace("${dataset.id}", UPLOAD_ID)
                routes.add((method, "/api/datasets" + endpoint))
    return routes


def _built_static_references():
    html = (FRONTEND / "index.html").read_text(encoding="utf-8")
    css = (FRONTEND / "src" / "index.css").read_text(encoding="utf-8")
    references = {
        value
        for value in re.findall(r"(?:href|src)=['\"]([^'\"]+)['\"]", html)
        if not value.startswith(("http://", "https://", "data:"))
    }
    references.update(
        value.strip()
        for value in re.findall(r"url\(([^)]+)\)", css)
        if not value.strip().startswith(("http://", "https://", "data:"))
    )
    return references


def test_every_frontend_api_route_is_allowed_by_the_gateway():
    routes = _client_api_routes() | _dataset_api_routes()
    assert routes
    for method, route in routes:
        assert allowed_api(method, route), f"Gateway blocks frontend request: {method} {route}"


def test_every_router_page_is_allowed_by_the_gateway(tmp_path):
    router = (FRONTEND / "src" / "App.jsx").read_text(encoding="utf-8")
    route_paths = {"/"}
    route_paths.update(
        "/" + path.lstrip("/")
        for path in re.findall(r"<Route\s+path=['\"]([^'\"]+)['\"]", router)
        if path != "*"
    )
    (tmp_path / "index.html").write_text("built app", encoding="utf-8")
    assert route_paths <= PAGE_ROUTES
    for route in route_paths:
        assert safe_static(route, tmp_path) == tmp_path / "index.html"


def test_frontend_static_references_are_safe_to_serve(tmp_path):
    references = _built_static_references()
    assert references
    (tmp_path / "index.html").write_text("built app", encoding="utf-8")
    (tmp_path / "assets").mkdir()

    for reference in references:
        reference = reference.strip("'\"")
        if reference.startswith("/src/"):
            source = FRONTEND / reference.lstrip("/")
            assert source.is_file()
            built_path = "/assets/app-bundle.js"
            (tmp_path / "assets" / "app-bundle.js").write_text("built", encoding="utf-8")
        elif reference.startswith("./src/"):
            source = FRONTEND / reference[2:]
            assert source.is_file()
            built_name = Path(reference).name
            built_path = "/assets/" + built_name
            (tmp_path / "assets" / built_name).write_bytes(source.read_bytes())
        elif reference.startswith("./assets/"):
            source = FRONTEND / "src" / reference[2:]
            assert source.is_file()
            built_name = Path(reference).name
            built_path = "/assets/" + built_name
            (tmp_path / "assets" / built_name).write_bytes(source.read_bytes())
        elif reference.startswith("/"):
            source = FRONTEND / "public" / reference.lstrip("/")
            assert source.is_file()
            destination = tmp_path / reference.lstrip("/")
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(source.read_bytes())
            built_path = reference
        else:
            source = FRONTEND / "src" / reference.removeprefix("./")
            assert source.is_file()
            built_name = Path(reference).name
            built_path = "/assets/" + built_name
            (tmp_path / "assets" / built_name).write_bytes(source.read_bytes())
        assert safe_static(built_path, tmp_path) is not None, f"Gateway blocks static reference {reference}"

    fallback = tmp_path / "backgrounds" / "dusk-grid-background.png"
    fallback.parent.mkdir(parents=True, exist_ok=True)
    fallback.write_bytes(
        (FRONTEND / "public" / "backgrounds" / "dusk-grid-background.png").read_bytes()
    )
    assert safe_static("/backgrounds/dusk-grid-background.png", tmp_path) is not None
    assert safe_static("/assets/%2e%2e/index.html", tmp_path) is None


def test_agent_posts_share_model_route_policy_and_limits():
    assert MODEL_ACCESS_ROUTES == {
        "/api/assistant/chat", "/api/agent/chat", "/api/agent/approve",
    }
    assert MODEL_CHAT_ROUTES == {"/api/assistant/chat", "/api/agent/chat"}
    for route in ("/api/agent/chat", "/api/agent/approve"):
        assert allowed_api("POST", route)
        assert not allowed_api("GET", route)
    assert MAX_REQUEST_BYTES == 100000


def test_dashboard_synthetic_day_builds_without_hosted_optional_dependencies():
    blocker = r"""
import builtins
blocked = {
    "matplotlib", "torch", "duckdb", "chromadb", "prefect",
    "sentence_transformers", "gymnasium", "fastapi",
}
original_import = builtins.__import__
def guarded_import(name, *args, **kwargs):
    if name.split(".", 1)[0] in blocked:
        raise ImportError("blocked hosted optional dependency: " + name)
    return original_import(name, *args, **kwargs)
builtins.__import__ = guarded_import
from datetime import datetime
from zoneinfo import ZoneInfo
from src.dashboard.api import _synthetic_dashboard_day
records, timezone = _synthetic_dashboard_day()
peak = max(records, key=lambda row: row["solar_kw"])
timestamp = datetime.fromisoformat(peak["timestamp"].replace("Z", "+00:00"))
local_hour = timestamp.astimezone(ZoneInfo(timezone)).hour
assert 11 <= local_hour <= 14, (timezone, local_hour)
print(timezone, local_hour)
"""
    environment = os.environ.copy()
    environment.pop("MPLBACKEND", None)
    result = subprocess.run(
        [sys.executable, "-c", blocker],
        cwd=ROOT,
        env=environment,
        capture_output=True,
        text=True,
        timeout=120,
    )
    assert result.returncode == 0, result.stderr
