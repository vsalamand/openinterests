import os
import pytest


@pytest.fixture(autouse=True)
def _mmt_key(request, monkeypatch):
    if request.node.nodeid.split("::")[0].endswith("test_fetch_live.py"):
        return  # let the real MMT_API_KEY (or its absence) govern the live test
    monkeypatch.setenv("MMT_API_KEY", "test-key")
