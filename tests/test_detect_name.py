import pytest

from good_pi_filter.detect_name import KOREAN_SURNAMES, detect_names
from good_pi_filter.models import PiiCategory


def test_surname_constants_no_duplicates():
    assert len(KOREAN_SURNAMES) == 81


def test_detect_label_names_particles_and_unicode_spaces():
    text = "담당자:\u00a0아미에르님의, 아미에르님, 홍길동이 / 이름\u3000-\u3000이순신 / 참석자: 김철수님, 모두 참석"
    res = detect_names(text)
    assert [m.value for m in res] == ["아미에르", "아미에르", "홍길동", "이순신", "김철수"]
    assert all(text[m.start : m.end] == m.value and m.category == PiiCategory.NAME for m in res)


@pytest.mark.parametrize(
    "text",
    [
        "작성자-권한, 이름-값, 파일이름: 보고서, 제품 이름: 김치찌개",
        "작성자: 미정, 담당자: 영업팀, 대표자: 익명",
    ],
)
def test_label_false_positives_blocked(text):
    assert detect_names(text) == []


def test_detect_honorific_tracks_particles_and_titles():
    text = "아미에르\u00a0님께, 김철수 학우에게는, 남궁민수 팀장입니다, 독고진 씨, 박민수 차장님, 이영희 부장에서, 변요한님"
    res = detect_names(text)
    assert [m.value for m in res] == ["아미에르", "김철수", "남궁민수", "독고진", "박민수", "이영희", "변요한"]
    assert all(text[m.start : m.end] == m.value and m.category == PiiCategory.NAME for m in res)


@pytest.mark.parametrize(
    "text",
    [
        "우리 학생은, 이번 팀장은, 오늘 사원 교육, 전체 학생이, 모든 학생, 우리 팀장님, 정말 씨가",
        "기획팀 팀장, 인사팀 과장, 임금님, 장관님, 지점장님, 고추씨, 아저씨, 수박씨, 해바라기씨",
        "학부모 님, 신청자 님, 지원자 님께, 관계자 님, 운영진 님, 선생님, 부모님",
        "변호사님, 공무원님, 연구원님, 상담원님",
        "김치찌개 맛집과 박물관 이유식 전시\n회식 마칩니다\n님들 수고하셨습니다",
    ],
)
def test_honorific_and_stopword_false_positives_blocked(text):
    assert detect_names(text) == []


def test_label_and_honorific_overlap_deduplicated():
    res = detect_names("작성자: 홍길동 님")
    assert len(res) == 1 and res[0].value == "홍길동" and res[0].category == PiiCategory.NAME


@pytest.mark.parametrize("bad", [None, 123, ["홍길동"]])
def test_detect_names_invalid_type(bad):
    with pytest.raises(TypeError):
        detect_names(bad)
