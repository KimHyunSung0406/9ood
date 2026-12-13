"""detect_finance 탐지 테스트. 모든 번호는 가상의 테스트용 값이다."""

import pytest

from good_pi_filter.detect_finance import detect_finance


def _found(text):
    return [(m.category, m.value) for m in detect_finance(text)]


@pytest.mark.parametrize("rrn", [
    "900101-1234567", "010203-3456789", "850630-2345678",
    "900101-5234567", "850630-6345678", "010203-7456789", "991231-8567890",  # 외국인등록번호
])
def test_rrn_detected(rrn):
    assert _found(f"주민번호 {rrn} 입니다") == [("RRN", rrn)]


@pytest.mark.parametrize("text", [
    "900101-9234567",   # 뒷자리 첫 숫자가 9 (1~8이 아님)
    "900101-0234567",   # 뒷자리 첫 숫자가 0
    "900101-5234567-01",  # 외국인 번호도 하이픈으로 이어진 코드는 제외
    "991332-1234567",   # 월이 13
    "900132-1234567",   # 일이 32
    "9001011234567",    # 하이픈 없음
    "1900101-1234567",  # 앞에 숫자가 더 붙음
    "900101-12345678",  # 뒤에 숫자가 더 붙음
    "900101-1234567-01",  # 하이픈으로 이어진 코드의 일부
])
def test_rrn_rejected(text):
    assert detect_finance(text) == []


@pytest.mark.parametrize("text, number", [
    ("국민은행 계좌번호: 123456-01-234567", "123456-01-234567"),
    ("카카오뱅크 3333-01-1234567로 송금", "3333-01-1234567"),
    ("농협 123-4567-8901-23", "123-4567-8901-23"),
    ("계좌 1234567890123 로 입금", "1234567890123"),
])
def test_account_detected_with_span(text, number):
    (m,) = detect_finance(text)
    start = text.index(number)
    assert (m.category, m.value) == ("ACCOUNT", number)
    assert (m.start, m.end) == (start, start + len(number))


@pytest.mark.parametrize("text", [
    "가격은 1234567890원",              # 문맥 키워드 없음
    "전화 010-1234-5678, 02-123-4567",  # 전화번호
    "계좌 010-1234-5678",               # 키워드 뒤 휴대전화
    "입금. 주문번호 20240101123456",     # 문장이 끊김
    "우리 집 1234567890123",            # '우리'는 일반 단어
    "입금일: 2026-12-09",               # 날짜
    "송금 10-20분 소요",                # 짧은 숫자열
    "계좌 문의 02-123-4567",            # 지역번호 전화
    "계좌 문의 01012345678",            # 하이픈 없는 휴대전화
    "계좌 문의 010-123-4567",           # 10자리 휴대전화
    "",
])
def test_account_rejected(text):
    assert detect_finance(text) == []


def test_foreign_rrn_is_rrn_category():
    assert _found("계좌 900101-5234567") == [("RRN", "900101-5234567")]


def test_rrn_wins_over_overlapping_account():
    assert _found("계좌 900101-1234567") == [("RRN", "900101-1234567")]


def test_results_sorted_by_start():
    text = "신한은행 110-123-456789 / 홍길동 900101-1234567"
    assert [m.category for m in detect_finance(text)] == ["ACCOUNT", "RRN"]


def test_non_str_raises_type_error():
    with pytest.raises(TypeError):
        detect_finance(None)
