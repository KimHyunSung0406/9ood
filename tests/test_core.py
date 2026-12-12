"""core 파이프라인 통합 테스트. 모든 번호와 이름은 가상의 값이다."""

from pathlib import Path

import pytest

from good_pi_filter.core import anonymize_file, read_document, remove_personal_info
from good_pi_filter.models import FilterConfig

SAMPLE = (
    "작성자: 홍길동\n연락처 010-1234-5678, gildong@domain.com\n"
    "주민번호 900101-1234567\n국민은행 계좌번호: 123456-01-234567\n"
)
RAW = ["홍길동", "010-1234-5678", "gildong@domain.com", "900101-1234567", "123456-01-234567"]
STATS = {"NAME": 1, "PHONE": 1, "EMAIL": 1, "RRN": 1, "ACCOUNT": 1}


def _run(tmp_path, name="a.txt", config=None, text=SAMPLE):
    src = tmp_path / name
    src.write_text(text, encoding="utf-8")
    out, stats = anonymize_file(str(src), str(tmp_path / "out" / name), config)
    return Path(out).read_text(encoding="utf-8"), stats


@pytest.mark.parametrize("name", ["sample.txt", "sample.md"])
def test_anonymize_file_txt_and_md(tmp_path, name):
    result, stats = _run(tmp_path, name)
    assert not any(raw in result for raw in RAW)
    assert "[이름]" in result and "[주민등록번호]" in result
    assert stats == STATS
    assert (tmp_path / name).read_text(encoding="utf-8") == SAMPLE  # 원본 유지


def test_dict_and_config_replacements(tmp_path):
    assert "<이름>" in _run(tmp_path, config={"NAME": "<이름>"})[0]
    assert "홍*동" in _run(tmp_path, config=FilterConfig(mode="asterisk"))[0]


def test_remove_personal_info():
    removed = remove_personal_info(SAMPLE)
    assert not any(raw in removed for raw in RAW) and "[" not in removed


def test_crlf_input_not_corrupted(tmp_path):
    (tmp_path / "a.txt").write_bytes("작성자: 홍길동\r\n끝\r\n".encode("utf-8"))
    out, _ = anonymize_file(str(tmp_path / "a.txt"), str(tmp_path / "b.txt"))
    assert b"\r\r" not in Path(out).read_bytes()


def test_errors(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text("hi", encoding="utf-8")
    (tmp_path / "bad.txt").write_bytes(b"\xff\xfe\x00")
    for bad in (lambda: anonymize_file(str(src), str(src)),
                lambda: read_document(str(tmp_path / "a.pdf")),
                lambda: read_document(str(tmp_path / "bad.txt"))):
        with pytest.raises(ValueError):
            bad()
    with pytest.raises(FileNotFoundError):
        read_document(str(tmp_path / "none.txt"))
    with pytest.raises(TypeError):
        anonymize_file(str(src), str(tmp_path / "o.txt"), 123)
    with pytest.raises(ValueError):  # 잘못된 유형 키
        anonymize_file(str(src), str(tmp_path / "o.txt"), {"email": "<메일>"})
    with pytest.raises(ValueError):  # 출력 확장자
        anonymize_file(str(src), str(tmp_path / "o.exe"))


def test_path_objects_and_default_output(tmp_path):
    src = tmp_path / "a.txt"
    src.write_text(SAMPLE, encoding="utf-8")
    out, _ = anonymize_file(src)
    assert out == str(tmp_path / "a_anonymized.txt")
