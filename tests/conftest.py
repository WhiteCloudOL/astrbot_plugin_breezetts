"""Isolated protocol fixtures without a running model or saved credentials."""

import copy
import importlib.util
import io
import os
import sys
import tempfile
import wave
from pathlib import Path
from unittest.mock import Mock

import pytest
from aiohttp import web
from aiohttp.test_utils import TestServer

ROOT = Path(__file__).resolve().parents[1]
HOST_ROOT = tempfile.TemporaryDirectory(
    prefix="breezetts-host-tests-", ignore_cleanup_errors=True
)
os.environ["ASTRBOT_ROOT"] = HOST_ROOT.name
# Host telemetry must not outlive the isolated test event loops.
os.environ["ASTRBOT_DISABLE_METRICS"] = "1"
spec = importlib.util.spec_from_file_location(
    "breezetts_test", ROOT / "__init__.py", submodule_search_locations=[str(ROOT)]
)
module = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = module
spec.loader.exec_module(module)

from breezetts_test.client import BreezeClient  # noqa: E402
from breezetts_test.service import BreezeService  # noqa: E402
from breezetts_test.settings import DEFAULTS  # noqa: E402


def pytest_addoption(parser):
    parser.addoption(
        "--require-integration",
        action="store_true",
        help="Require host, provider wire and speech coverage with no skipped tests",
    )


def pytest_sessionfinish(session, exitstatus):
    """Fail the integration lane when its required coverage was skipped.

    Args:
        session: Finished pytest session containing the collected test items.
        exitstatus: Pytest's original exit status before coverage enforcement.
    """
    if not session.config.getoption("--require-integration"):
        return
    required = {"test_host.py", "test_provider_wire.py", "test_speech.py"}
    collected = {Path(item.path).name for item in session.items}
    reporter = session.config.pluginmanager.get_plugin("terminalreporter")
    if required - collected or reporter.stats.get("skipped"):
        reporter.write_sep(
            "=", "Required integration coverage is missing or skipped", red=True
        )
        session.exitstatus = pytest.ExitCode.TESTS_FAILED


def pytest_unconfigure(config):
    HOST_ROOT.cleanup()


class SavedConfig(dict):
    """Provide the injected configuration persistence contract for unit tests."""

    def save_config(self):
        self.saved = copy.deepcopy(dict(self))


@pytest.fixture
def config():
    return SavedConfig(copy.deepcopy(DEFAULTS))


@pytest.fixture
def wav_audio():
    target = io.BytesIO()
    with wave.open(target, "wb") as audio:
        audio.setnchannels(1)
        audio.setsampwidth(2)
        audio.setframerate(24000)
        audio.writeframes(b"\x01\x00" * 24000 * 4)
    return target.getvalue()


@pytest.fixture
async def server():
    servers = []

    async def start(handler):
        app = web.Application()
        app.router.add_route("*", "/{tail:.*}", handler)
        instance = TestServer(app)
        await instance.start_server()
        servers.append(instance)
        return str(instance.make_url("/")).rstrip("/")

    yield start
    for instance in servers:
        await instance.close()


@pytest.fixture
def test_logger():
    return Mock(spec_set=["debug", "info", "warning", "error"])


@pytest.fixture
def log_messages(test_logger):
    def messages():
        return [
            message % tuple(args) if args else message
            for _, (message, *args), _ in test_logger.method_calls
        ]

    return messages


@pytest.fixture
def client(test_logger):
    return BreezeClient(test_logger)


@pytest.fixture
async def service(config, tmp_path, test_logger):
    instance = BreezeService(config, tmp_path / "audio", test_logger)
    await instance.start()
    yield instance
    await instance.close()
