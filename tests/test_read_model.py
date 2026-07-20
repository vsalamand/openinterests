import json
from pathlib import Path

from openinterests.read_model import ReadModel, read_from_model, read_to_model

FIX = Path(__file__).resolve().parent / "fixtures"
DICT = json.loads((FIX / "2026-07-16-1228Z-read.json").read_text(encoding="utf-8"))


def test_round_trip_model_read_model():
    m1 = ReadModel(**DICT)
    read = read_from_model(m1)
    m2 = read_to_model(read)
    assert m1 == m2  # compares by field values; avoids int/float dict mismatch


def test_extra_fields_forbidden():
    import pytest
    bad = dict(DICT)
    bad["surprise"] = 1
    with pytest.raises(Exception):
        ReadModel(**bad)
