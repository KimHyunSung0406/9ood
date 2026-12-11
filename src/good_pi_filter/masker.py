"""탐지된 개인정보를 비식별화한다."""

import re

from .models import DEFAULT_REPLACEMENTS, FilterConfig, MaskMode, PiiMatch


def _merge(text, matches):
    """겹치는 구간을 합쳐 (시작, 끝, 유형) 목록을 만든다."""
    spans = []
    for m in sorted(matches, key=lambda m: (m.start, -m.end)):
        if m.end > len(text) or text[m.start:m.end] != m.value:
            raise ValueError(f"원문과 맞지 않는 위치: ({m.start}, {m.end})")
        if m.start == m.end:
            continue
        kind = m.category
        if spans and m.start < spans[-1][1]:
            start, end, old = spans[-1]
            spans[-1] = (start, max(end, m.end), old)
        else:
            spans.append((m.start, m.end, kind))
    return spans


def _stars(value, keep_first=0, keep_last=0):
    """숫자 중 앞뒤 일부만 남기고 별표 처리한다(구분자는 유지)."""
    total = sum(c.isdigit() for c in value)
    out, seen = [], 0
    for c in value:
        if c.isdigit():
            seen += 1
            if keep_first < seen <= total - keep_last:
                c = "*"
        out.append(c)
    return "".join(out)


def _asterisk(value, kind):
    """유형별 부분 별표 마스킹을 적용한다."""
    if kind == "NAME":
        if len(value) < 3:
            return value[0] + "*" if len(value) == 2 else "*"
        return value[0] + "*" * (len(value) - 2) + value[-1]
    if kind == "EMAIL" and "@" in value:
        local, domain = value.split("@", 1)
        keep = 2 if len(local) > 2 else len(local) - 1
        return local[:keep] + "*" * (len(local) - keep) + "@" + domain
    if kind == "PHONE":
        groups = list(re.finditer(r"\d+", value))
        if len(groups) >= 3:  # 가운데 번호만 가림
            s, e = groups[-2].span()
            return value[:s] + "*" * (e - s) + value[e:]
        return _stars(value, keep_first=3, keep_last=4)
    if kind == "RRN":
        return _stars(value, keep_first=6)
    if kind == "ACCOUNT":
        return _stars(value, keep_last=4)
    return "*" * len(value)


def _label(index):
    """0, 1, ..., 26을 A, B, ..., AA로 바꾼다."""
    label = ""
    index += 1
    while index:
        index, rest = divmod(index - 1, 26)
        label = chr(ord("A") + rest) + label
    return label


def _pseudonyms(text, spans):
    """등장 순서대로 각 구간의 가명을 정한다."""
    seen, counts, result = {}, {}, []
    for start, end, kind in spans:
        value = text[start:end]
        if kind in ("PHONE", "RRN", "ACCOUNT"):
            value = re.sub(r"\D", "", value)
        elif kind == "EMAIL":
            value = value.lower()
        if (kind, value) not in seen:
            counts[kind] = counts.get(kind, 0) + 1
            name = DEFAULT_REPLACEMENTS[kind].strip("[]")
            seen[kind, value] = f"[{name}_{_label(counts[kind] - 1)}]"
        result.append(seen[kind, value])
    return result


def mask(text: str, matches: list[PiiMatch], config: FilterConfig) -> str:
    """개인정보를 설정된 방식으로 비식별화한다.

    Args:
        text (str): 원본 텍스트.
        matches (list[PiiMatch]): 확정된 탐지 결과. 위치와 원문이 일치해야 한다.
        config (FilterConfig): 마스킹 모드와 태그 대체 문자열 설정.

    Returns:
        str: 비식별화가 완료된 새 텍스트.

    Raises:
        ValueError: 지원하지 않는 모드이거나 위치와 원문이 맞지 않는 경우.

    Examples:
        >>> match = PiiMatch(0, 3, "NAME", "홍길동")
        >>> mask("홍길동님", [match], FilterConfig(mode="asterisk"))
        '홍*동님'
    """
    mode = MaskMode(config.mode)
    spans = _merge(text, matches)
    if mode == "tag":
        new = [config.replacement_for(k) for _, _, k in spans]
    elif mode == "asterisk":
        new = [_asterisk(text[s:e], k) for s, e, k in spans]
    elif mode == "pseudonym":
        new = _pseudonyms(text, spans)
    else:
        new = [""] * len(spans)
    # 뒤에서부터 바꿔야 앞쪽 위치가 밀리지 않는다.
    for (start, end, _), repl in reversed(list(zip(spans, new))):
        text = text[:start] + repl + text[end:]
    return text
    if mode == "tag":
        new = [config.replacement_for(k) for _, _, k in spans]
    elif mode == "asterisk":
        new = [_asterisk(text[s:e], k) for s, e, k in spans]
    elif mode == "pseudonym":
        new = _pseudonyms(text, spans)
    else:
        new = [""] * len(spans)
    # 뒤에서부터 바꿔야 앞쪽 위치가 밀리지 않는다.
    for (start, end, _), repl in reversed(list(zip(spans, new))):
        text = text[:start] + repl + text[end:]
    return text
