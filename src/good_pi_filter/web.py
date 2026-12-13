"""Streamlit 웹 인터페이스. 실행: ``streamlit run src/good_pi_filter/web.py``"""

from __future__ import annotations

from good_pi_filter.core import SUPPORTED_SUFFIXES, detect_personal_info, summarize_changes
from good_pi_filter.masker import mask
from good_pi_filter.models import DEFAULT_REPLACEMENTS, FilterConfig, MaskMode, PiiCategory
from good_pi_filter.saver import make_output_path

MODE_LABELS = {"tag": "태그 ([이름])", "asterisk": "별표 (홍*동)",
               "pseudonym": "가명 ([이름_A])", "delete": "삭제"}


def process_text(text: str, config: FilterConfig) -> tuple[str, dict[str, int]]:
    """텍스트에서 개인정보를 탐지해 비식별화하고 유형별 건수를 센다.

    Args:
        text (str): 원본 텍스트.
        config (FilterConfig): 마스킹 모드와 대체 문자열, 사용자 사전 설정.

    Returns:
        tuple[str, dict[str, int]]: 비식별화된 텍스트와 유형별 탐지 건수.

    Raises:
        TypeError: ``text``나 ``config`` 타입이 잘못된 경우.
        ValueError: 탐지 결과의 위치가 원문과 맞지 않는 경우.

    Examples:
        >>> process_text("주민번호 900101-1234567", FilterConfig())[0]
        '주민번호 [주민등록번호]'
    """
    matches = detect_personal_info(text, config)
    return mask(text, matches, config), summarize_changes(matches)


def decode_upload(name: str, data: bytes) -> str:
    """업로드된 파일 내용을 UTF-8 텍스트로 해석한다(줄바꿈은 그대로 둔다).

    Args:
        name (str): 업로드 파일 이름. 확장자는 ``.txt`` 또는 ``.md``여야 한다.
        data (bytes): 파일 내용.

    Returns:
        str: 해석된 텍스트(UTF-8 BOM은 제거한다).

    Raises:
        ValueError: 지원하지 않는 확장자이거나 UTF-8이 아닌 경우.

    Examples:
        >>> decode_upload("a.txt", "안녕".encode("utf-8"))
        '안녕'
    """
    suffix = make_output_path(name).suffix.lower()
    if suffix not in SUPPORTED_SUFFIXES:
        raise ValueError(f"지원하지 않는 파일 형식입니다: {suffix or '(확장자 없음)'}")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("UTF-8로 읽을 수 없는 파일입니다.") from None


def build_config(
    mode: str,
    replacements: dict[str, str],
    custom: str,
    whitelist: str,
    use_ml: bool = False,
) -> FilterConfig:
    """화면 입력값으로 ``FilterConfig``를 만든다.

    Args:
        mode (str): 마스킹 모드(``tag``/``asterisk``/``pseudonym``/``delete``).
        replacements (dict[str, str]): 유형별 대체 문자열. 빈 값은 무시한다.
        custom (str): 강제 마스킹 단어. 한 줄에 하나씩 적는다.
        whitelist (str): 마스킹하지 않을 예외 단어. 한 줄에 하나씩 적는다.
        use_ml (bool): 무표지 자유 텍스트용 문맥 이름 분류기 활성화 여부. 기본 ``False``.

    Returns:
        FilterConfig: 입력값이 반영된 설정.

    Raises:
        TypeError: ``use_ml``이 ``bool``이 아닌 경우.
        ValueError: 모드나 유형이 올바르지 않거나 두 단어 목록이 겹치는 경우.

    Examples:
        >>> build_config("tag", {"NAME": ""}, "아미에르\\n\\n", "").custom_targets
        ['아미에르']
        >>> build_config("tag", {}, "", "", use_ml=True).use_ml
        True
    """
    words = lambda text: [w.strip() for w in text.splitlines() if w.strip()]
    return FilterConfig(
        mode=mode, replacements={k: v for k, v in replacements.items() if v},
        custom_targets=words(custom), whitelist=words(whitelist), use_ml=use_ml,
    )


def run() -> None:
    """Streamlit 화면을 그린다. ``streamlit run``으로 실행할 때만 호출된다."""
    import streamlit as st

    st.set_page_config(page_title="9ood PI Filter", layout="wide")
    st.title("9ood PI Filter")
    st.info("문서는 디스크에 저장되지 않고 메모리에서만 처리됩니다. "
            "인터넷에 공개 배포한 경우에는 민감한 문서를 올리지 마세요.")
    with st.sidebar:
        mode = st.selectbox("마스킹 모드", list(MODE_LABELS), format_func=MODE_LABELS.get)
        replacements = {}
        if mode == "tag":
            for c in PiiCategory:
                replacements[c.value] = st.text_input(f"{c.value} 대체 문자열",
                                                      placeholder=DEFAULT_REPLACEMENTS[c.value])
        custom = st.text_area("강제 마스킹 단어 (한 줄에 하나)")
        whitelist = st.text_area("예외 단어 (한 줄에 하나)")
        use_ml = st.checkbox(
            "문맥 기반 이름 탐지 (ML)",
            help="라벨·호칭이 없는 문장에서도 주변 조사·서술어 문맥으로 이름을 보조 탐지합니다.",
        )
    upload = st.file_uploader("파일 업로드 (.txt, .md)", type=["txt", "md"])
    pasted = st.text_area("또는 텍스트 붙여넣기", height=160)
    if upload is None and not pasted.strip():
        st.caption("파일을 올리거나 텍스트를 붙여 넣으세요.")
        return
    name = upload.name if upload else "pasted.txt"
    try:
        text = decode_upload(name, upload.getvalue()) if upload else pasted
        cfg = build_config(mode, replacements, custom, whitelist, use_ml=use_ml)
        result, stats = process_text(text, cfg)
    except ValueError as exc:
        st.error(f"오류: {exc}")
        return
    left, right = st.columns(2)
    left.subheader("원문")
    left.text_area("원문", text, height=300, disabled=True, label_visibility="collapsed")
    right.subheader("결과")
    right.text_area("결과", result, height=300, disabled=True, label_visibility="collapsed")
    st.table({"유형": list(stats), "건수": list(stats.values())})
    st.download_button("결과 다운로드", result.encode("utf-8"),
                       file_name=make_output_path(name).name, mime="text/plain")


if __name__ == "__main__":
    run()
