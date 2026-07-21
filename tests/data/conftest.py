import os
import pytest


@pytest.fixture(autouse=True)
def _mmt_key(monkeypatch):
    monkeypatch.setenv("MMT_API_KEY", "test-key")
