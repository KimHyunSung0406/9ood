"""이름 문맥 분류기 학습 스크립트 및 패키지 가중치 파일 검증 테스트."""

import gzip
import importlib.util
import json
from pathlib import Path

import pytest

ROOT_DIR = Path(__file__).resolve().parents[1]
SCRIPT_PATH = ROOT_DIR / "scripts" / "train_name_ml.py"
WEIGHTS_PATH = ROOT_DIR / "src" / "good_pi_filter" / "name_context_weights.json.gz"


def _read_weights(path: Path) -> dict:
    with gzip.open(path, "rt", encoding="utf-8") as f:
        return json.load(f)


def _load_train_module():
    spec = importlib.util.spec_from_file_location("train_name_ml", SCRIPT_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_bundled_weights_file_schema_and_dimensions():
    assert WEIGHTS_PATH.is_file()
    data = _read_weights(WEIGHTS_PATH)
    assert data["ngram_range"] == [2, 5]
    size = len(data["vocab"])
    assert size > 100
    assert len(data["idf"]) == size and len(data["coef"]) == size
    assert isinstance(data["intercept"], float)


def test_train_and_save_weights_reproducible(tmp_path):
    pytest.importorskip("sklearn")
    mod = _load_train_module()
    first = _read_weights(mod.train_and_save_weights(tmp_path / "first.json.gz"))
    second = _read_weights(mod.train_and_save_weights(tmp_path / "second.json.gz"))
    assert first == second
    committed = _read_weights(WEIGHTS_PATH)
    assert first["vocab"] == committed["vocab"]
    assert first["idf"] == pytest.approx(committed["idf"], abs=1e-3)
    assert first["coef"] == pytest.approx(committed["coef"], abs=1e-3)
    assert first["intercept"] == pytest.approx(committed["intercept"], abs=1e-3)
