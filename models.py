"""탐지기와 마스킹 모듈이 공통으로 사용하는 데이터 모델.
 
``PiiMatch``는 탐지 결과 한 건을, ``FilterConfig``는 탐지·마스킹 설정을 나타낸다.
카테고리 값은 ``core.py``와 같은 소문자 문자열(예: ``"email"``)로 통일하며,
입력은 대소문자를 구분하지 않는다.
"""
 
from __future__ import annotations
 
from dataclasses import dataclass, field
from enum import Enum
 
 
class PiiCategory(str, Enum):
    """개인정보 유형. 값은 소문자 문자열이다."""
 
    NAME = "name"
    EMAIL = "email"
    PHONE = "phone"
    RRN = "rrn"
    ACCOUNT = "account"
 
 
class MaskMode(str, Enum):
    """마스킹 모드.
 
    Attributes:
        TAG: 유형별 대체 문자열로 치환한다 (예: ``[이메일]``).
        ASTERISK: 일부 글자를 별표로 가린다.
        PSEUDONYM: 같은 값은 항상 같은 가명으로 치환한다.
        DELETE: 해당 문자열을 삭제한다.
    """
 
    TAG = "tag"
    ASTERISK = "asterisk"
    PSEUDONYM = "pseudonym"
    DELETE = "delete"
 
 
#: 유형별 기본 대체 문자열 (``tag`` 모드에서 사용).
DEFAULT_REPLACEMENTS = {
    "name": "[이름]",
    "email": "[이메일]",
    "phone": "[전화번호]",
    "rrn": "[주민등록번호]",
    "account": "[계좌번호]",
}
 
 
def _check(value: str | Enum, enum: type[Enum], label: str) -> str:
    """값을 소문자 문자열로 정규화하고 ``enum``에 속하는지 검사한다."""
    value = str(getattr(value, "value", value)).lower()
    if value not in {m.value for m in enum}:
        raise ValueError(f"알 수 없는 {label}: {value!r}")
    return value
 
 
@dataclass(frozen=True)
class PiiMatch:
    """탐지된 개인정보 한 건. 실제 값인 ``value``는 ``repr``에서 제외한다.
 
    Attributes:
        start: 원문에서의 시작 위치 (포함, 0 이상).
        end: 원문에서의 끝 위치 (미포함, ``start`` 이상).
        category: 개인정보 유형. ``PiiCategory`` 또는 그 값(문자열).
        value: 탐지된 원문 문자열.
 
    Raises:
        ValueError: 위치가 올바르지 않거나 유형을 알 수 없는 경우.
 
    Examples:
        >>> m = PiiMatch(0, 3, "NAME", "홍길동")
        >>> m.category, m.end - m.start
        ('name', 3)
    """
 
    start: int
    end: int
    category: str | PiiCategory
    value: str = field(repr=False)
 
    def __post_init__(self) -> None:
        if self.start < 0 or self.end < self.start:
            raise ValueError(f"잘못된 위치: {self.start}, {self.end}")
        object.__setattr__(self, "category", _check(self.category, PiiCategory, "유형"))
 
 
@dataclass
class FilterConfig:
    """탐지 및 마스킹 설정.
 
    Attributes:
        mode: 마스킹 모드. ``MaskMode`` 또는 그 값(문자열). 기본값은 ``"tag"``.
        replacements: 유형별 대체 문자열. 지정하지 않은 유형은 기본값을 사용한다.
        custom_targets: 유형과 상관없이 강제로 마스킹할 단어 목록.
        whitelist: 마스킹하지 않을 예외 단어 목록.
 
    Raises:
        ValueError: 모드나 유형이 올바르지 않거나, 같은 단어가
            ``custom_targets``와 ``whitelist``에 모두 있는 경우.
 
    Examples:
        >>> cfg = FilterConfig(mode="delete", replacements={"name": "<이름>"})
        >>> cfg.mode, cfg.replacement_for("name"), cfg.replacement_for("email")
        ('delete', '<이름>', '[이메일]')
    """
 
    mode: str | MaskMode = MaskMode.TAG.value
    replacements: dict[str, str] = field(default_factory=dict)
    custom_targets: list[str] = field(default_factory=list)
    whitelist: list[str] = field(default_factory=list)
 
    def __post_init__(self) -> None:
        self.mode = _check(self.mode, MaskMode, "마스킹 모드")
        custom = {_check(k, PiiCategory, "유형"): v for k, v in self.replacements.items()}
        if overlap := set(self.custom_targets) & set(self.whitelist):
            raise ValueError(f"custom_targets와 whitelist 중복: {sorted(overlap)}")
        self.replacements = {**DEFAULT_REPLACEMENTS, **custom}
 
    def replacement_for(self, category: str | PiiCategory) -> str:
        """유형에 해당하는 대체 문자열을 반환한다.
 
        Args:
            category (str | PiiCategory): 개인정보 유형.
 
        Returns:
            str: 해당 유형의 대체 문자열.
 
        Raises:
            ValueError: 알 수 없는 유형인 경우.
 
        Examples:
            >>> FilterConfig().replacement_for("email")
            '[이메일]'
        """
        return self.replacements[_check(category, PiiCategory, "유형")]
