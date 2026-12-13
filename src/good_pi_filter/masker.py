"""탐지된 개인정보를 비식별화한다."""

import re

from .models import DEFAULT_REPLACEMENTS, FilterConfig, MaskMode, PiiMatch

# 별표 모드에서 전화번호·계좌번호의 숫자 중 최소한 가려야 하는 비율.
# 목표 비율이 아니라 하한이다: 이 값에 걸리지 않는 입력은 원래 규칙대로 가린다.
# 031-123-4567(10자리 중 3자리, 30%)보다 낮아야 기존 형식이 유지된다.
_MIN_MASK_RATIO = 0.25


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
    if total <= keep_first + keep_last:
        keep_first = keep_last = 0  # 남길 자리가 없으면 숫자를 모두 가림
    out, seen = [], 0
    for c in value:
        if c.isdigit():
            seen += 1
            if keep_first < seen <= total - keep_last:
                c = "*"
        out.append(c)
    return "".join(out)


def _min_ratio(value, masked):
    """가려진 숫자가 ``_MIN_MASK_RATIO`` 미만이면 숫자를 모두 가린다."""
    total = sum(c.isdigit() for c in value)
    if masked.count("*") < total * _MIN_MASK_RATIO:
        return _stars(value)
    return masked


def _asterisk(value, kind):
    """유형별 부분 별표 마스킹을 적용한다.

    전화번호와 계좌번호는 가려지는 숫자가 전체 숫자의 ``_MIN_MASK_RATIO``
    미만이면 숫자를 모두 가린다 (예: ``1234-5678`` -> ``****-****``).
    전화번호는 숫자 묶음이 3개 이상이면 가운데 묶음만 가리고, 아니면 앞 3자리와
    뒤 4자리를 남기므로 하이픈 모양에 따라 결과가 다를 수 있다
    (``02-123-4567`` -> ``02-***-4567``, ``02-1234567`` -> ``**-*******``).
    """
    if kind == "NAME":
        if len(value) < 3:
            return value[0] + "*" if len(value) == 2 else "*"
        return value[0] + "*" * (len(value) - 2) + value[-1]
    if kind == "EMAIL" and "@" in value:
        local, domain = value.split("@", 1)
        keep = 2 if len(local) > 2 else max(len(local) - 1, 0)
        return local[:keep] + "*" * (len(local) - keep) + "@" + domain
    if kind == "PHONE":
        groups = list(re.finditer(r"\d+", value))
        if len(groups) >= 3:  # 가운데 번호만 가림
            s, e = groups[-2].span()
            return _min_ratio(value, value[:s] + "*" * (e - s) + value[e:])
        return _min_ratio(value, _stars(value, keep_first=3, keep_last=4))
    if kind == "RRN":
        return _stars(value, keep_first=6)
    if kind == "ACCOUNT":
        return _min_ratio(value, _stars(value, keep_last=4))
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


def _overlay(text, matches):
    """각 탐지 결과의 별표를 원문 위에 겹쳐, 부분 겹침에도 새지 않게 한다."""
    chars = list(text)
    for m in matches:
        if m.value:
            for i, c in enumerate(_asterisk(m.value, m.category), m.start):
                if c == "*":
                    chars[i] = c
    return "".join(chars)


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
        return _overlay(text, matches)
    elif mode == "pseudonym":
        new = _pseudonyms(text, spans)
    else:
        new = [""] * len(spans)
    # 조각을 모아 한 번에 합치면 위치가 밀리지 않는다.
    parts, last = [], 0
    for (start, end, _), repl in zip(spans, new):
        parts += [text[last:start], repl]
        last = end
    return "".join(parts) + text[last:]
