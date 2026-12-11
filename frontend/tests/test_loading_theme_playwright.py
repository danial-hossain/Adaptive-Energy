import os
import re
import time
from math import pow

import pytest
from playwright.sync_api import sync_playwright


BASE_URL = os.environ.get("PLAYWRIGHT_BASE_URL", "http://127.0.0.1:4173")
SLOW_ROUTE_CHUNK = re.compile(r".*/assets/(OverviewDashboard|AboutPage|DocsPage)-.*\.js$")
SLOW_APP_BUNDLE = re.compile(r".*/assets/index-.*\.js$")
ALL_ROUTES = [
    "/", "/energy", "/data", "/forecasting", "/battery", "/adaptive",
    "/comparison", "/risk", "/assistant", "/explorer", "/research",
    "/docs", "/about",
]


def contrast_ratio(foreground, background=(6, 15, 46)):
    def luminance(rgb):
        linear = []
        for channel in rgb:
            channel = channel / 255
            linear.append(channel / 12.92 if channel <= 0.04045 else pow((channel + 0.055) / 1.055, 2.4))
        return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]

    lighter, darker = sorted((luminance(foreground), luminance(background)), reverse=True)
    return (lighter + 0.05) / (darker + 0.05)


@pytest.fixture(scope="module")
def browser():
    with sync_playwright() as playwright:
        instance = playwright.chromium.launch(headless=True)
        yield instance
        instance.close()


def test_branded_cold_start_loader_uses_the_dark_first_paint(browser):
    page = browser.new_page(viewport={"width": 1440, "height": 960})
    page.add_init_script("localStorage.setItem('energy-appearance', 'light')")

    def delay_app_bundle(route):
        time.sleep(1.5)
        route.continue_()

    page.route(SLOW_APP_BUNDLE, delay_app_bundle)
    page.goto(BASE_URL, wait_until="commit")
    loader = page.locator("#cold-start-loader")
    loader.wait_for()
    assert loader.get_by_text("Adaptive Energy Brain").is_visible()
    assert loader.get_by_text("Waking up the free server, about 30-60 s on first visit").is_visible()
    assert page.locator("html").evaluate("(element) => element.classList.contains('dark')")
    assert not page.locator("html").evaluate("(element) => element.classList.contains('light')")
    assert page.locator("body").evaluate(
        "(element) => getComputedStyle(element).backgroundColor"
    ) == "rgb(6, 15, 46)"
    assert "dusk-grid-background.png" in page.locator("body").evaluate(
        "(element) => getComputedStyle(element).backgroundImage"
    )
    page.wait_for_function(
        "() => performance.getEntriesByType('resource').some((entry) => entry.name.includes('dusk-grid-background.png') && entry.responseEnd > 0)"
    )
    page.unroute(SLOW_APP_BUNDLE, delay_app_bundle)
    page.get_by_role("heading", level=1).wait_for()
    page.context.close()


@pytest.mark.parametrize(
    ("path", "chunk_name"),
    [
        ("/", "OverviewDashboard"),
        ("/about", "AboutPage"),
        ("/docs", "DocsPage"),
    ],
)
def test_slow_route_chunk_keeps_dark_layout_visible(browser, path, chunk_name):
    context = browser.new_context(viewport={"width": 1440, "height": 960}, reduced_motion="reduce")
    page = context.new_page()
    session = context.new_cdp_session(page)
    session.send("Network.enable")
    session.send(
        "Network.emulateNetworkConditions",
        {
            "offline": False,
            "latency": 300,
            "downloadThroughput": 180_000,
            "uploadThroughput": 64_000,
            "connectionType": "cellular3g",
        },
    )

    def delay_route_chunk(route):
        if chunk_name in route.request.url:
            time.sleep(1.5)
        route.continue_()

    page.route(SLOW_ROUTE_CHUNK, delay_route_chunk)
    page.goto(f"{BASE_URL}{path}", wait_until="commit")
    page.get_by_role("status", name="Loading page").wait_for()

    assert page.locator(".app-sidebar").is_visible()
    assert page.locator(".app-content main").is_visible()
    assert page.locator(".loading-glass-panel").first.evaluate(
        "(element) => getComputedStyle(element).backgroundColor"
    ) == "rgba(8, 18, 52, 0.4)"
    assert page.locator("html").evaluate("(element) => element.classList.contains('dark')")
    assert page.locator("body").evaluate(
        "(element) => getComputedStyle(element).backgroundColor"
    ) == "rgb(6, 15, 46)"

    page.unroute(SLOW_ROUTE_CHUNK, delay_route_chunk)
    page.get_by_role("heading", level=1).wait_for()
    context.close()


def test_text_contrast_is_accessible_on_every_page(browser):
    context = browser.new_context(viewport={"width": 1440, "height": 960}, color_scheme="dark")
    page = context.new_page()
    for path in ALL_ROUTES:
        page.goto(f"{BASE_URL}{path}", wait_until="domcontentloaded")
        page.locator("main h1").wait_for()
        for selector in (".sidebar-group h2", ".system-status-row", "main h1", "main p"):
            locator = page.locator(selector).first
            if locator.count() == 0:
                continue
            color = locator.evaluate("(element) => getComputedStyle(element).color")
            channels = tuple(map(int, re.findall(r"\d+", color)[:3]))
            assert contrast_ratio(channels) >= 4.5, f"{path} {selector} {color}"

    for selector in (".question-chip", ".agent-mode-toggle", ".agent-chat-assistant", ".agent-chat-input"):
        locator = page.locator(selector).first
        if locator.count():
            color = locator.evaluate("(element) => getComputedStyle(element).color")
            channels = tuple(map(int, re.findall(r"\d+", color)[:3]))
            assert contrast_ratio(channels) >= 4.5, f"{selector} {color}"
    context.close()
