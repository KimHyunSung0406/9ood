"""탐지기와 마스킹 모듈이 공통으로 사용하는 데이터 모델."""

from dataclasses import dataclass, field
from enum import Enum


class PiiCategory(str, Enum):
    """개인정보 유형."""

    NAME = "NAME"
    EMAIL = "EMAIL"
    PHONE = "PHONE"
    RRN = "RRN"
    ACCOUNT = "ACCOUNT"


class MaskMode(str, Enum):
    """마스킹 모드."""

    TAG = "tag"
    ASTERISK = "asterisk"
    PSEUDONYM = "pseudonym"
    DELETE = "delete"


DEFAULT_REPLACEMENTS = {
    "NAME": "[이름]",
    "EMAIL": "[이메일]",
    "PHONE": "[전화번호]",
    "RRN": "[주민등록번호]",
    "ACCOUNT": "[계좌번호]",
}


def _check(value: str, enum: type[Enum], label: str) -> str:
    value = getattr(value, "value", value)
    if value not in {m.value for m in enum}:
        raise ValueError(f"알 수 없는 {label}: {value!r}")
    return value


@dataclass(frozen=True)
class PiiMatch:
    """탐지된 개인정보 한 건. ``value``는 ``repr``에서 제외한다.

    Attributes:
        start, end: 원문 내 위치 (``start`` 포함, ``end`` 미포함).
        category, value: 개인정보 유형(``PiiCategory`` 값)과 탐지된 원문 문자열.
    """

    start: int
    end: int
    category: str
    value: str = field(repr=False)

    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError(f"잘못된 위치: {self.start}, {self.end}")
        object.__setattr__(self, "category", _check(self.category, PiiCategory, "유형"))


@dataclass
class FilterConfig:
    """탐지 및 마스킹 설정.

    Attributes:
        mode: 마스킹 모드 (tag/asterisk/pseudonym/delete). 기본 ``tag``.
        replacements: 유형별 대체 문자열. 미지정 유형은 기본값 사용.
        custom_targets: 유형과 무관하게 강제로 마스킹할 단어 목록.
        whitelist: 마스킹하지 않을 예외 단어 목록 (``custom_targets``와 겹치면 오류).
        use_ml: 무표지 자유 텍스트용 문맥 이름 분류기 활성화 여부. 기본 ``False``.
    """

    mode: str = MaskMode.TAG.value
    replacements: dict[str, str] = field(default_factory=dict)
    custom_targets: list[str] = field(default_factory=list)
    whitelist: list[str] = field(default_factory=list)
    use_ml: bool = False

    def __post_init__(self) -> None:
        if not isinstance(self.use_ml, bool):
            raise TypeError("use_ml은 bool이어야 합니다")
        self.mode = _check(self.mode, MaskMode, "마스킹 모드")
        custom = {_check(k, PiiCategory, "유형"): v for k, v in self.replacements.items()}
        if overlap := set(self.custom_targets) & set(self.whitelist):
            raise ValueError(f"custom_targets와 whitelist 중복: {sorted(overlap)}")
        self.replacements = {**DEFAULT_REPLACEMENTS, **custom}

    def replacement_for(self, category: str) -> str:
        """유형에 해당하는 대체 문자열을 반환한다.

        Args:
            category (str): 개인정보 유형. ``PiiCategory`` 값 또는 그 문자열.

        Returns:
            str: 해당 유형의 대체 문자열.

        Raises:
            ValueError: 알 수 없는 유형인 경우.

        Examples:
            >>> FilterConfig().replacement_for("EMAIL")
            '[이메일]'
        """
        return self.replacements[_check(category, PiiCategory, "개인정보 유형")]
