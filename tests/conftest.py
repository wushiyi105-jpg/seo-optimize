"""Shared fixtures for seo_optimize tests."""
from __future__ import annotations

import copy
import json
import os
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest

from seo_optimize.domain.facts import compute_facts
from seo_optimize.domain.store import Store
from tests.fixture_model import StubModel, build_output, facts_from_payload

ROOT = Path(__file__).resolve().parents[1]
SAMPLE_PATH = ROOT / "examples" / "seo-optimize-case.json"


@pytest.fixture(scope="session")
def sample_case() -> dict[str, Any]:
    return json.loads(SAMPLE_PATH.read_text(encoding="utf-8"))


@pytest.fixture()
def case(sample_case: dict[str, Any]) -> dict[str, Any]:
    return copy.deepcopy(sample_case)


@pytest.fixture()
def facts(case: dict[str, Any]) -> dict[str, Any]:
    return compute_facts(case)


@pytest.fixture()
def stub() -> Iterator[StubModel]:
    with StubModel() as server:
        yield server


@pytest.fixture()
def model_env(stub: StubModel) -> Iterator[StubModel]:
    keys = {
        "SEO_OPTIMIZE_MODEL_BASE_URL": stub.base_url,
        "SEO_OPTIMIZE_MODEL_API_KEY": "synthetic-key",
        "SEO_OPTIMIZE_MODEL_NAME": "synthetic-model",
        "SEO_OPTIMIZE_MODEL_TIMEOUT": "5",
    }
    previous = {key: os.environ.get(key) for key in keys}
    os.environ.update(keys)
    try:
        yield stub
    finally:
        for key, value in previous.items():
            if value is None:
                os.environ.pop(key, None)
            else:
                os.environ[key] = value


@pytest.fixture()
def store(tmp_path: Path) -> Iterator[Store]:
    instance = Store(tmp_path / "seo.sqlite3")
    try:
        yield instance
    finally:
        instance.close()


@pytest.fixture()
def output(facts: dict[str, Any]) -> dict[str, Any]:
    return build_output(facts)


__all__ = ["facts_from_payload"]
