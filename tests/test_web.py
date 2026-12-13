"""웹 인터페이스 로직 테스트(Streamlit 없이 실행). 모든 이름과 번호는 가상의 값이다."""

from pathlib import Path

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


def test_build_config_and_process_text_use_ml():
    text = "오후에 민수랑 회의했다."
    assert process_text(text, build_config("tag", {}, "", "")) == (
        text,
        {"NAME": 0, "EMAIL": 0, "PHONE": 0, "RRN": 0, "ACCOUNT": 0},
    )
    cfg = build_config("tag", {}, "", "", use_ml=True)
    assert cfg.use_ml is True
    result, stats = process_text(text, cfg)
    assert result == "오후에 [이름]랑 회의했다." and stats["NAME"] == 1
    with pytest.raises(TypeError):
        build_config("tag", {}, "", "", use_ml="yes")


def test_streamlit_sidebar_ml_checkbox():
    pytest.importorskip("streamlit")
    from streamlit.testing.v1 import AppTest

    web_path = Path(__file__).resolve().parents[1] / "src/good_pi_filter/web.py"
    at = AppTest.from_file(str(web_path)).run()
    at.main.text_area[0].set_value("오후에 민수랑 회의했다.").run()
    assert at.main.text_area[2].value == "오후에 민수랑 회의했다."
    at.sidebar.checkbox[0].check().run()
    assert at.main.text_area[2].value == "오후에 [이름]랑 회의했다."
