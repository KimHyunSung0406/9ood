"""파일 읽기, 탐지, 마스킹/삭제, 저장을 하나로 잇는 비식별화 파이프라인."""

from __future__ import annotations

import dataclasses
import os
from pathlib import Path

from .detect_contact import detect_contacts
from .detect_finance import detect_finance
from .detect_name import detect_names_and_resolve
from .masker import mask
from .models import FilterConfig, MaskMode, PiiMatch
from .saver import save_anonymized_text, summarize_changes

SUPPORTED_SUFFIXES = (".txt", ".md")
PathLike = str | os.PathLike


def _to_config(replacements: dict | FilterConfig | None) -> FilterConfig:
    if replacements is None:
        return FilterConfig()
    if isinstance(replacements, FilterConfig):
        return replacements
    if isinstance(replacements, dict):
        return FilterConfig(replacements=replacements)
    raise TypeError("replacements는 dict, FilterConfig 또는 None이어야 합니다.")


def read_document(path: PathLike) -> str:
    """``.txt``/``.md`` 파일을 UTF-8 텍스트로 읽는다(줄바꿈은 LF로 통일).

    Args:
        path (str | os.PathLike): 파일 경로. 확장자는 ``.txt`` 또는 ``.md``여야 한다.

    Returns:
        str: 파일 내용.

    Raises:
        ValueError: 지원하지 않는 확장자이거나 UTF-8로 읽을 수 없는 경우.
        FileNotFoundError: 파일이 없는 경우.

    Examples:
        >>> read_document("a.pdf")
        Traceback (most recent call last):
            ...
        ValueError: 지원하지 않는 파일 형식입니다: .pdf
    """
    suffix = Path(path).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"지원하지 않는 파일 형식입니다: {suffix or '(확장자 없음)'}")
    try:
        with open(path, encoding="utf-8-sig") as f:
            return f.read()
    except UnicodeDecodeError:
        raise ValueError("UTF-8로 읽을 수 없는 파일입니다.") from None


def detect_personal_info(text: str, replacements: dict | FilterConfig | None = None) -> list[PiiMatch]:
    """주민등록번호, 계좌번호, 연락처, 이름을 한 번에 탐지한다.

    Args:
        text (str): 검사할 텍스트.
        replacements (dict | FilterConfig | None): 대체 설정. ``custom_targets``와
            ``whitelist``가 탐지에 반영된다.

    Returns:
        list[PiiMatch]: 시작 위치 순으로 정렬되고 겹침이 정리된 탐지 결과.

    Raises:
        TypeError: ``text``나 ``replacements`` 타입이 잘못된 경우.
        ValueError: ``replacements``의 유형 키나 모드 값이 올바르지 않은 경우.

    Examples:
        >>> [(m.category, m.value) for m in detect_personal_info("주민번호 900101-1234567")]
        [('RRN', '900101-1234567')]
    """
    config = _to_config(replacements)
    structured = [*detect_finance(text), *detect_contacts(text)]
    return detect_names_and_resolve(text, matches=structured, config=config)


def replace_personal_info(text: str, replacements: dict | FilterConfig | None = None) -> str:
    """탐지된 개인정보를 설정된 방식(태그, 별표, 가명)으로 바꾼다.

    Args:
        text (str): 원본 텍스트.
        replacements (dict | FilterConfig | None): ``dict``면 유형별 대체 문자열,
            ``FilterConfig``면 마스킹 모드 포함 설정. 기본은 태그 방식.

    Returns:
        str: 비식별화된 새 텍스트.

    Raises:
        TypeError: ``text``나 ``replacements`` 타입이 잘못된 경우.
        ValueError: ``replacements``의 유형 키나 모드 값이 올바르지 않은 경우.

    Examples:
        >>> replace_personal_info("주민번호 900101-1234567")
        '주민번호 [주민등록번호]'
    """
    config = _to_config(replacements)
    return mask(text, detect_personal_info(text, config), config)


def remove_personal_info(text: str, replacements: dict | FilterConfig | None = None) -> str:
    """탐지된 개인정보를 삭제한다(주변 공백은 그대로 남는다).

    Args:
        text (str): 원본 텍스트.
        replacements (dict | FilterConfig | None): 탐지 설정. 모드는 항상 삭제.

    Returns:
        str: 개인정보 구간이 지워진 새 텍스트.

    Raises:
        TypeError: ``text``나 ``replacements`` 타입이 잘못된 경우.
        ValueError: ``replacements``의 유형 키나 모드 값이 올바르지 않은 경우.

    Examples:
        >>> remove_personal_info("주민번호 900101-1234567 입니다")
        '주민번호  입니다'
    """
    config = dataclasses.replace(_to_config(replacements), mode=MaskMode.DELETE.value)
    return mask(text, detect_personal_info(text, config), config)


def anonymize_file(
    input_path: PathLike, output_path: PathLike | None = None,
    replacements: dict | FilterConfig | None = None,
) -> tuple[str, dict[str, int]]:
    """파일을 읽어 비식별화한 뒤 새 파일로 저장하고 유형별 통계를 반환한다.

    Args:
        input_path (str | os.PathLike): 입력 파일 경로(``.txt``/``.md``).
        output_path (str | os.PathLike | None): 결과 파일 경로(``.txt``/``.md``).
            상위 폴더가 없으면 만든다. ``None``이면 ``<이름>_anonymized<확장자>``.
        replacements (dict | FilterConfig | None): 대체 설정. 기본은 태그 방식.

    Returns:
        tuple[str, dict[str, int]]: 결과 파일 경로와 유형별 탐지 건수(탐지 안 된 유형은 0).

    Raises:
        FileNotFoundError: 입력 파일이 없는 경우.
        TypeError: ``replacements`` 타입이 잘못된 경우.
        ValueError: ``replacements``의 유형 키나 모드 값이 올바르지 않거나, 입력이
            지원하지 않는 형식·UTF-8이 아니거나, 출력 확장자가 ``.txt``/``.md``가
            아니거나, 출력 경로가 입력 경로와 같은 경우.

    Examples:
        >>> import tempfile
        >>> src = Path(tempfile.mkdtemp(), "in.txt")
        >>> _ = src.write_text("주민번호 900101-1234567", encoding="utf-8")
        >>> anonymize_file(src, src.with_name("out.txt"))[1]["RRN"]
        1
    """
    if output_path is not None and Path(output_path).suffix.lower() not in SUPPORTED_SUFFIXES:
        raise ValueError("출력 파일 확장자는 .txt 또는 .md여야 합니다.")
    config = _to_config(replacements)
    text = read_document(input_path)
    matches = detect_personal_info(text, config)
    saved = save_anonymized_text(mask(text, matches, config), input_path, output_path)
    return saved, summarize_changes(matches)
