import pytest
from fastapi.testclient import TestClient
from src.app import app
from src.service import reset_state
import mocks.calendar_mock as cal


@pytest.fixture(autouse=True)
def reset_env():
    reset_state()
    cal.behavior_map.clear()
    yield


@pytest.fixture
def client():
    return TestClient(app)
