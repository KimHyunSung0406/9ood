"""비식별화 결과를 새 파일로 저장하고 유형별 처리 건수를 요약하는 모듈."""

from pathlib import Path

from good_pi_filter.models import PiiCategory, PiiMatch


def make_output_path(input_path):
    """원본 파일 경로로 기본 출력 파일 경로를 만든다.

    Args:
        input_path (str | Path): 원본 파일 경로.

    Returns:
        Path: 같은 폴더, 같은 확장자에 ``_anonymized``가 붙은 경로.

    Examples:
        >>> make_output_path("docs/report.md").name
        'report_anonymized.md'
    """
    path = Path(input_path)
    # 예: memo.txt -> memo_anonymized.txt
    new_name = path.stem + "_anonymized" + path.suffix
    return path.parent / new_name


def save_anonymized_text(text, input_path, output_path=None):
    """비식별화된 텍스트를 원본과 다른 새 파일로 저장한다.

    원본 파일은 수정하지 않는다.

    Args:
        text (str): 비식별화가 끝난 텍스트.
        input_path (str | Path): 원본 파일 경로.
        output_path (str | Path | None): 저장할 파일 경로.
            ``None``이면 ``원본이름_anonymized.확장자``로 저장한다.

    Returns:
        str: 저장된 파일 경로.

    Raises:
        TypeError: ``text``가 문자열이 아닌 경우.
        ValueError: ``output_path``가 원본 파일과 같은 경우.

    Examples:
        >>> save_anonymized_text("이메일: [이메일]", "memo.txt")  # doctest: +SKIP
        'memo_anonymized.txt'
    """
    if not isinstance(text, str):
        raise TypeError("text는 문자열이어야 합니다")

    input_file = Path(input_path)

    if output_path is None:
        output_file = make_output_path(input_file)
    else:
        output_file = Path(output_path)

    # 원본 파일을 덮어쓰면 안 되니까 같은 파일인지 확인한다
    # (resolve를 하면 "./memo.txt"와 "memo.txt"를 같은 경로로 바꿔준다)
    if output_file.resolve() == input_file.resolve():
        raise ValueError("원본 파일과 같은 경로에는 저장할 수 없습니다")

    # 저장할 폴더가 없으면 만든다
    output_file.parent.mkdir(parents=True, exist_ok=True)

    output_file.write_text(text, encoding="utf-8")
    return str(output_file)


def summarize_changes(matches):
    """탐지된 개인정보를 유형별로 센다. 개인정보 원문은 결과에 넣지 않는다.

    Args:
        matches (list[PiiMatch]): 확정된 개인정보 탐지 목록.

    Returns:
        dict[str, int]: 유형별 처리 건수. 탐지되지 않은 유형은 0이다.

    Raises:
        TypeError: 목록 안에 ``PiiMatch``가 아닌 값이 있는 경우.

    Examples:
        >>> summarize_changes([PiiMatch(0, 16, "EMAIL", "test@example.com")])
        {'NAME': 0, 'EMAIL': 1, 'PHONE': 0, 'RRN': 0, 'ACCOUNT': 0}
    """
    # PiiCategory에 있는 유형을 모두 0으로 시작한다
    # (새 유형이 models.py에 추가되면 여기도 자동으로 따라간다)
    result = {category.value: 0 for category in PiiCategory}

    for match in matches:
        if not isinstance(match, PiiMatch):
            raise TypeError("matches에는 PiiMatch만 들어갈 수 있습니다")
        # 원문(match.value)은 쓰지 않고 유형만 센다
        result[match.category] = result[match.category] + 1

    return result
