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
            detect_names("민수가 회의에 늦었다", use_ml=True)
    finally:
        _load_model.cache_clear()


def test_ml_detects_unseen_sentences_not_in_training_templates(tmp_path):
    pytest.importorskip("sklearn")
    assert WEIGHTS_PATH.is_file()
    with pytest.raises(FileNotFoundError):
        detect_ml_names("민수가 회의에 늦었다", weights_path=tmp_path / "missing.json.gz")
    text = "아침부터 민수가 세미나에 늦었다. 방금 아미에르가 수정본을 메신저로 공유했다. 급히 백현우에게 검토를 부탁했다."
    assert detect_names(text) == []
    res = detect_names(text, use_ml=True)
    assert [m.value for m in res] == ["민수", "아미에르", "백현우"]
    assert all(text[m.start : m.end] == m.value and m.category == PiiCategory.NAME for m in res)


@pytest.mark.parametrize("text", ["삼성이 신제품을 발표했다", "의사가 진단서를 작성했다", "기자가 현장을 질문했다", "누나가 먼저 퇴근했다", "매니저가 일정을 공유했다", "점심에 김치찌개가 맛있었다"])
def test_ml_blocks_occupations_kinship_brands_and_respects_whitelist(text):
    pytest.importorskip("sklearn")
    assert detect_names(text, use_ml=True) == []
    assert [m.value for m in detect_names_and_resolve("민수가 회의에 늦었다.", config=FilterConfig(whitelist=["민수"]), use_ml=True)] == []
