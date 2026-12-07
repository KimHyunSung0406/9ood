import pytest

from good_pi_filter.detect_contact import detect_contacts, detect_emails, detect_phones


def test_detect_email():
    text = "연락처: test@example.com"
    result = detect_emails(text)

    assert len(result) == 1
    assert result[0].category == "EMAIL"
    assert result[0].value == "test@example.com"
    assert text[result[0].start:result[0].end] == "test@example.com"


def test_detect_multiple_emails():
    result = detect_emails("a.b+c@mail.co.kr 와 x@y.com")
    assert [m.value for m in result] == ["a.b+c@mail.co.kr", "x@y.com"]


@pytest.mark.parametrize("text", ["이메일 없음", "abc@", "@naver.com"])
def test_email_not_detected(text):
    assert detect_emails(text) == []


@pytest.mark.parametrize(
    "phone",
    [
        "010-1234-5678",
        "01012345678",
        "010 1234 5678",
        "02-123-4567",
        "031-1234-5678",
        "070-1234-5678",
    ],
)
def test_detect_phone(phone):
    text = f"전화: {phone} 입니다"
    result = detect_phones(text)

    assert len(result) == 1
    assert result[0].category == "PHONE"
    assert result[0].value == phone
    assert text[result[0].start:result[0].end] == phone


@pytest.mark.parametrize(
    "text",
    [
        "2026-11-16",
        "주문번호 1234567890123",
        "99010123456780",
        "010-1234-56789",
        "123-02-1234-5678",
        "010-1234-5678-99",
        "9-010-1234-5678",
    ],
)
def test_phone_false_positive(text):
    assert detect_phones(text) == []


@pytest.mark.parametrize(
    "text, expected",
    [
        ("문의(010-1234-5678)", "010-1234-5678"),
        ("번호는 02-123-4567.", "02-123-4567"),
        ("010-1234-5678, 02-123-4567", "010-1234-5678"),
    ],
)
def test_phone_with_punctuation(text, expected):
    result = detect_phones(text)
    assert result[0].value == expected


def test_detect_contacts_sorted():
    result = detect_contacts("전화 010-1234-5678, 메일 test@example.com")

    assert [m.category for m in result] == ["PHONE", "EMAIL"]
    assert result[0].start < result[1].start


def test_detect_contacts_empty():
    assert detect_contacts("개인정보 없음") == []


@pytest.mark.parametrize("func", [detect_emails, detect_phones, detect_contacts])
@pytest.mark.parametrize("bad", [None, 123, ["test@example.com"]])
def test_invalid_type(func, bad):
    with pytest.raises(TypeError):
        func(bad)
