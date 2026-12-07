import pytest

from good_pi_filter.detect_name import detect_names


def test_detect_label_names_and_foreign_multi():
    text = "담당자: 아미에르, 홍길동, 연락처: 010-1234-5678 / 이름 - 이순신 / 참석자: 김철수님"
    res = detect_names(text)
    assert [m.value for m in res] == ["아미에르", "홍길동", "이순신", "김철수"]
    assert all(text[m.start : m.end] == m.value and m.category == "NAME" for m in res)


@pytest.mark.parametrize(
    "text",
    [
        "작성자-권한, 이름-값, 파일이름: 보고서, 제품이름: 김치찌개",
        "작성자: 미정, 담당자: 없음, 대표자: 익명",
    ],
)
def test_label_false_positives_blocked(text):
    assert detect_names(text) == []


def test_detect_honorific_two_tracks_and_compound_surnames():
    text = "아미에르 님, 김철수 학우, 남궁민수 팀장, 독고진 씨께 전달"
    res = detect_names(text)
    assert [m.value for m in res] == ["아미에르", "김철수", "남궁민수", "독고진"]
    assert all(text[m.start : m.end] == m.value for m in res)


@pytest.mark.parametrize(
    "text",
    [
        "아저씨, 아가씨, 날씨, 글씨, 수박씨, 해바라기씨",
        "선생님, 부모님, 사장님, 하나님, 고객님, 변호사님, 이모님, 선배님",
        "대학 교수, 고등 학생, 신입 사원, 개발 팀장, 마케팅 과장, 인턴 학생, 수석 연구원",
        "김치찌개 맛집과 박물관 이유식 전시\n회식 마칩니다\n님들 수고하셨습니다",
    ],
)
def test_honorific_and_prose_false_positives_blocked(text):
    assert detect_names(text) == []


def test_label_and_honorific_overlap_deduplicated():
    text = "작성자: 홍길동 님"
    res = detect_names(text)
    assert len(res) == 1 and res[0].value == "홍길동"


@pytest.mark.parametrize("bad", [None, 123, ["홍길동"]])
def test_detect_names_invalid_type(bad):
    with pytest.raises(TypeError):
        detect_names(bad)
