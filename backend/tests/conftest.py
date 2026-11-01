import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(scope="session")
def legacy_dataset():
    """Attractions and travel times exactly as the original thesis code read them from MySQL."""
    return json.loads((FIXTURES / "legacy_dataset.json").read_text(encoding="utf-8"))
