"""웹 인터페이스 로직 테스트(Streamlit 없이 실행). 모든 이름과 번호는 가상의 값이다."""

import pytest

from good_pi_filter.models import FilterConfig
from good_pi_filter.web import build_config, decode_upload, process_text

SAMPLE = (
    "작성자: 홍길동\n연락처 010-1234-5678, gildong@domain.com\n"
    "주민번호 900101-1234567\n국민은행 계좌번호: 123456-01-234567\n"
)
RAW = ["홍길동", "010-1234-5678", "gildong@domain.com", "900101-1234567", "123456-01-234567"]


@pytest.mark.parametrize("mode", ["tag", "asterisk", "pseudonym", "delete"])
def test_process_text_modes(mode):
    result, stats = process_text(SAMPLE, FilterConfig(mode=mode))
    assert stats == {"NAME": 1, "EMAIL": 1, "PHONE": 1, "RRN": 1, "ACCOUNT": 1}
    if mode != "asterisk":  # 별표는 일부 글자를 남긴다
        assert not any(raw in result for raw in RAW)
    if mode == "tag":
        assert "[주민등록번호]" in result


def test_build_config_parses_words_and_replacements():
    config = build_config("tag", {"NAME": "<이름>", "EMAIL": ""}, "아미에르\n\n 비밀 \n", "홍길동 ")
    assert config.custom_targets == ["아미에르", "비밀"] and config.whitelist == ["홍길동"]
    assert config.replacement_for("NAME") == "<이름>" and config.replacement_for("EMAIL") == "[이메일]"
    result, _ = process_text("아미에르 문서, 작성자: 홍길동", config)
    assert result == "<이름> 문서, 작성자: 홍길동"


@pytest.mark.parametrize("args", [("foo", {}, "", ""), ("tag", {"email": "x"}, "", ""),
                                  ("tag", {}, "가", "가")])
def test_build_config_errors(args):
    with pytest.raises(ValueError):
        build_config(*args)


def test_decode_upload():
    assert decode_upload("a.md", "안녕\r\n".encode("utf-8-sig")) == "안녕\r\n"
    for name, data in (("a.pdf", b"secret"), ("a.txt", b"secret\xff")):
        with pytest.raises(ValueError) as info:
            decode_upload(name, data)
        assert "secret" not in str(info.value)
