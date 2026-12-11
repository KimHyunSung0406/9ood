import pytest

from good_pi_filter import detect_names, detect_names_and_resolve
from good_pi_filter.detect_name import _SURNAME_CHARS, KOREAN_SURNAMES
from good_pi_filter.models import FilterConfig, PiiCategory, PiiMatch


def test_surname_constants_no_duplicates():
    assert len(_SURNAME_CHARS) == len(KOREAN_SURNAMES) == 81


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


def test_detect_markdown_table_blank_line_reset_and_repeated_header():
    text = (
        "옵션: 이름 | 이메일 중 선택\n| 메모 | 이름 |\n| - | :---: |\n"
        "| A \\| B | 아미에르님, 홍길동 |\n| 메모 | 이름 |\n| 비고 | 영업팀 |\n\n"
        "메모 | 참고 사항\n| 제품 | 가격 |\n| 포도 | 2000 |\n"
        "```md\n~~~\n| 이름 | 비고 |\n| --- | --- |\n| 박지성 | 무시 |\n```\n"
    )
    res = detect_names(text)
    assert [m.value for m in res] == ["아미에르", "홍길동"]
    assert all(text[m.start : m.end] == m.value and m.category == PiiCategory.NAME for m in res)


def test_resolve_custom_targets_boundaries_and_whitelist():
    text = "아미에르가 쓴 홍길동전, 유진투자증권과 철수야, hong@example.com, 작성자: 홍길동"
    incoming = [PiiMatch(27, 43, PiiCategory.EMAIL, "hong@example.com")]
    cfg = FilterConfig(custom_targets=["", "아미에르", "유진", "철수"], whitelist=["홍길동전", "example"])
    res = detect_names_and_resolve(text, matches=incoming, config=cfg)
    assert [(m.category, m.value) for m in res] == [
        (PiiCategory.NAME, "아미에르"), (PiiCategory.NAME, "철수"),
        (PiiCategory.EMAIL, "hong@example.com"), (PiiCategory.NAME, "홍길동"),
    ]


def test_resolve_union_merges_partial_overlaps_preserving_typed_category():
    text = "연락처 010-1234-5678 / a01012345678@gmail.com / 남궁민수 팀장"
    incoming = [PiiMatch(4, 17, PiiCategory.PHONE, "010-1234-5678"), PiiMatch(20, 42, PiiCategory.EMAIL, "a01012345678@gmail.com"), PiiMatch(21, 32, PiiCategory.PHONE, "01012345678"), PiiMatch(45, 48, PiiCategory.NAME, "남궁민")]
    res = detect_names_and_resolve(text, matches=incoming, config=FilterConfig(custom_targets=["연락처 010-"]))
    assert [(m.category, m.value) for m in res] == [
        (PiiCategory.PHONE, "연락처 010-1234-5678"), (PiiCategory.EMAIL, "a01012345678@gmail.com"), (PiiCategory.NAME, "남궁민수"),
    ]


def test_detect_names_and_resolve_invalid_args():
    with pytest.raises(TypeError):
        detect_names_and_resolve("홍길동 님", config="bad")
    with pytest.raises(TypeError):
        detect_names_and_resolve("홍길동 님", matches=["not-a-match"])
