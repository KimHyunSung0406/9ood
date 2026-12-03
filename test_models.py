import pytest

import good_pi_filter.models as md


def test_pii_match():
    m = md.PiiMatch(start=0, end=13, category="phone", value="010-1234-5678")
    assert (m.start, m.end, m.category, m.value) == (0, 13, "phone", "010-1234-5678")
    assert md.PiiMatch(0, 3, md.PiiCategory.EMAIL, "a@b").category == "email"
    assert "010-1234-5678" not in repr(m)
    with pytest.raises(AttributeError):  # frozen
        m.start = 5


@pytest.mark.parametrize("args", [(-1, 2, "name"), (5, 2, "name"), (0, 1, "X")])
def test_pii_match_invalid(args):
    with pytest.raises(ValueError):
        md.PiiMatch(*args, "x")


def test_filter_config_defaults():
    cfg = md.FilterConfig()
    assert cfg.mode == "tag"
    assert cfg.replacements == md.DEFAULT_REPLACEMENTS
    assert cfg.custom_targets == [] and cfg.whitelist == []
    modes = ["tag", "asterisk", "pseudonym", "delete"]
    assert [md.FilterConfig(mode=m).mode for m in modes] == modes
    assert md.FilterConfig(mode=md.MaskMode.DELETE).mode == "delete"


def test_replacement_for():
    cfg = md.FilterConfig(replacements={"name": "<이름>"})
    assert cfg.replacement_for("name") == "<이름>"
    assert cfg.replacement_for("phone") == "[전화번호]"
    with pytest.raises(ValueError):
        cfg.replacement_for("UNKNOWN")


@pytest.mark.parametrize(
    "kwargs",
    [
        {"mode": "blur"},
        {"replacements": {"ADDRESS": "[주소]"}},
        {"custom_targets": ["홍길동"], "whitelist": ["홍길동"]},
    ],
)
def test_filter_config_invalid_options(kwargs):
    with pytest.raises(ValueError):
        md.FilterConfig(**kwargs)
