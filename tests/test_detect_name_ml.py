import sys

import pytest

from good_pi_filter import detect_names, detect_names_and_resolve
from good_pi_filter.detect_name_ml import WEIGHTS_PATH, _load_model, detect_ml_names
from good_pi_filter.models import FilterConfig, PiiCategory


def test_missing_sklearn_and_invalid_type(monkeypatch):
    with pytest.raises(TypeError):
        detect_ml_names(123)
    _load_model.cache_clear()
    monkeypatch.setitem(sys.modules, "sklearn", None)
    monkeypatch.setitem(sys.modules, "sklearn.feature_extraction.text", None)
    try:
        with pytest.raises(ImportError, match=r"good_pi_filter\[ml\]"):
            detect_names("이번 발표는 아미에르가 맡았다", use_ml=True)
    finally:
        _load_model.cache_clear()


def test_ml_weights_loaded_and_detects_unseen_names(tmp_path):
    pytest.importorskip("sklearn")
    assert WEIGHTS_PATH.is_file()
    with pytest.raises(FileNotFoundError):
        detect_ml_names("이번 발표는 아미에르가 맡았다", weights_path=tmp_path / "missing.json.gz")
    text = "이번 발표는 아미에르가 맡았다. 어제 정해인이 보고서를 보냈다. 자료를 김민지에게 전달했다."
    assert detect_names(text) == []
    res = detect_names(text, use_ml=True)
    assert [m.value for m in res] == ["아미에르", "정해인", "김민지"]
    assert all(text[m.start : m.end] == m.value and m.category == PiiCategory.NAME for m in res)


@pytest.mark.parametrize("text", ["점심에 김치찌개가 맛있었다", "주말에 박물관이 열렸다", "어제 담당자가 보고서를 보냈다", "오늘 팀장님이 발표했다", "네트워크 연결이 지연됐다"])
def test_ml_context_blocks_non_name_nouns_and_respects_whitelist(text):
    pytest.importorskip("sklearn")
    assert detect_names(text, use_ml=True) == []
    assert [m.value for m in detect_names_and_resolve("어제 정해인이 보고서를 보냈다.", config=FilterConfig(whitelist=["정해인"]), use_ml=True)] == []
