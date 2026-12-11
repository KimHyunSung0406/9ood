"""Unit tests for good_pi_filter.saver."""

from pathlib import Path

import pytest

from good_pi_filter import summarize_changes as core_summarize_changes
from good_pi_filter.models import PiiMatch
from good_pi_filter.saver import make_output_path, save_anonymized_text, summarize_changes

ORIGINAL = "작성자: 홍길동\n이메일: test@example.com\n연락처: 010-1234-5678"
ANONYMIZED = "작성자: [이름]\n이메일: [이메일]\n연락처: [전화번호]"


# normal: default output path keeps the folder and the extension
@pytest.mark.parametrize(
    "input_path, expected_name",
    [
        ("memo.txt", "memo_anonymized.txt"),
        ("docs/report.md", "report_anonymized.md"),
        ("data/list.csv", "list_anonymized.csv"),
    ],
)
def test_make_output_path_keeps_extension(input_path, expected_name):
    output = make_output_path(input_path)

    assert output.name == expected_name
    assert output.parent == Path(input_path).parent


# normal: new file is created and the original file is unchanged
def test_save_creates_new_file_and_keeps_original(tmp_path):
    source = tmp_path / "memo.txt"
    source.write_text(ORIGINAL, encoding="utf-8")

    saved = save_anonymized_text(ANONYMIZED, source)

    assert saved == str(tmp_path / "memo_anonymized.txt")
    assert (tmp_path / "memo_anonymized.txt").read_text(encoding="utf-8") == ANONYMIZED
    assert source.read_text(encoding="utf-8") == ORIGINAL


# normal: explicit output path (including a new sub folder) is used
def test_save_to_given_output_path(tmp_path):
    source = tmp_path / "notes.md"
    source.write_text(ORIGINAL, encoding="utf-8")
    target = tmp_path / "out" / "result.md"

    saved = save_anonymized_text(ANONYMIZED, str(source), str(target))

    assert saved == str(target)
    assert target.read_text(encoding="utf-8") == ANONYMIZED


# wrong input: saving over the original file must raise ValueError
def test_save_refuses_to_overwrite_original(tmp_path, monkeypatch):
    source = tmp_path / "memo.txt"
    source.write_text(ORIGINAL, encoding="utf-8")
    monkeypatch.chdir(tmp_path)

    with pytest.raises(ValueError):
        save_anonymized_text(ANONYMIZED, source, source)
    with pytest.raises(ValueError):
        save_anonymized_text(ANONYMIZED, "memo.txt", "./memo.txt")
    assert source.read_text(encoding="utf-8") == ORIGINAL


# normal: counts by category and never includes the original values
def test_summarize_changes_counts_without_values():
    matches = [
        PiiMatch(5, 8, "NAME", "홍길동"),
        PiiMatch(14, 30, "EMAIL", "test@example.com"),
        PiiMatch(36, 49, "PHONE", "010-1234-5678"),
        PiiMatch(60, 73, "PHONE", "010-9876-5432"),
    ]

    result = summarize_changes(matches)

    assert result == {"NAME": 1, "EMAIL": 1, "PHONE": 2, "RRN": 0, "ACCOUNT": 0}
    for match in matches:
        assert match.value not in str(result)


# boundary / wrong input: empty list gives zeros, non-PiiMatch raises TypeError
def test_summarize_changes_empty_and_wrong_input():
    assert summarize_changes([]) == {
        "NAME": 0, "EMAIL": 0, "PHONE": 0, "RRN": 0, "ACCOUNT": 0
    }
    with pytest.raises(TypeError):
        summarize_changes([{"category": "EMAIL", "value": "test@example.com"}])


# normal: the public core function gives the same result
def test_core_summarize_changes_uses_saver():
    matches = [PiiMatch(0, 16, "EMAIL", "test@example.com")]
    assert core_summarize_changes(matches) == summarize_changes(matches)
