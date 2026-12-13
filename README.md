# good_pi_filter

개인 문서를 검토하거나 공유하는 학생, 연구자, 소규모 조직을 위해 `.txt` 및 `.md` 문서 내 개인정보를 자동으로 탐지하고 비식별화하는 Python 패키지입니다.

## 1. What it does

이 Python 패키지는 지정된 문서 형식에서 이름, 이메일 주소, 전화번호, 주민등록번호, 계좌번호 등 지원하는 개인정보를 탐지하고, 사용자가 지정한 문자열로 마스킹하거나 삭제합니다. 개인정보 유형별 처리 건수를 요약하고, 입력 파일은 보존한 채 비식별화된 결과를 새 파일로 저장해 개인 문서를 공유하거나 공개하기 전 검토를 돕습니다.

* **탐지 대상 유형(5종)**: 이름(`NAME`), 이메일(`EMAIL`), 전화번호(`PHONE`), 주민등록번호(`RRN`), 은행명·키워드 문맥 기반 계좌번호(`ACCOUNT`)
* **비식별화 모드(4종)**: 유형별 태그 치환(`tag`, 기본값), 부분 별표 마스킹(`asterisk`), 동일 값 일관 가명화(`pseudonym`), 문자열 삭제(`delete`)
* **이름 탐지 범위 및 한계**: 일반 명사 오탐을 방지하기 위해 기본적으로 라벨(`작성자: 홍길동`), 호칭·직함(`홍길동 님`, `김철수 팀장`), 마크다운 표(`이름`·`담당자` 열) 단서를 기준으로 탐지합니다. `FilterConfig`의 `custom_targets`에는 단서가 없어도 강제로 마스킹할 단어를(`NAME` 유형으로 치환), `whitelist`에는 마스킹하지 않고 원문 그대로 남길 예외 단어를 지정할 수 있으며, 최종 공유 전에는 사용자가 결과 파일을 직접 검토해야 합니다.

## 2. Installation

```bash
pip install -i https://test.pypi.org/simple/ good-pi-filter
```

### 웹 화면 (선택)

저장소를 내려받은 뒤 `web` 선택 의존성(`streamlit`, Apache-2.0)을 설치하면 브라우저에서 텍스트를 붙여 넣거나 파일을 올려 결과를 확인할 수 있습니다. 사이드바에서 마스킹 모드, 사용자 사전(`custom_targets`/`whitelist`), 문맥 기반 이름 탐지(`use_ml`) 옵션을 선택할 수 있습니다.

```bash
pip install -e ".[web]"
streamlit run src/good_pi_filter/web.py
```

## 3. Quick start

```python
from good_pi_filter import anonymize_file

saved_path, stats = anonymize_file(
    "personal_data.txt",
    output_path="personal_data_anonymized.txt",
)
print(saved_path)  # personal_data_anonymized.txt
print(stats)       # {'NAME': 1, 'EMAIL': 1, 'PHONE': 1, 'RRN': 0, 'ACCOUNT': 0}
```

입력 파일(`personal_data.txt`):

```text
작성자: 홍길동
연락처 010-1234-5678, gildong@domain.com
```

결과 파일(`personal_data_anonymized.txt`):

```text
작성자: [이름]
연락처 [전화번호], [이메일]
```

* 지원 형식: `.txt`, `.md` (UTF-8)
* 원본 파일은 바뀌지 않고, 결과는 새 파일로 저장됩니다 (`output_path`를 생략하면 원본과 같은 폴더에 `<원본파일명>_anonymized<확장자>`로 자동 저장됩니다).
* `stats`에는 유형별 탐지 건수만 들어 있고 개인정보 값은 들어 있지 않습니다.

### 대체 방식 바꾸기

세 번째 인자 `replacements`로 대체 문자열이나 마스킹 모드를 바꿀 수 있습니다.
dict의 키는 `NAME`, `EMAIL`, `PHONE`, `RRN`, `ACCOUNT` 중 하나이며 대문자로 써야 합니다 (`"name"`처럼 소문자를 쓰면 `ValueError`).

```python
from good_pi_filter import anonymize_file
from good_pi_filter.models import FilterConfig

# 유형별 대체 문자열 지정
anonymize_file("personal_data.txt", "out_custom.txt", {"NAME": "<이름>"})
# 작성자: <이름>
# 연락처 [전화번호], [이메일]

# 마스킹 모드 지정 (tag / asterisk / pseudonym / delete)
anonymize_file("personal_data.txt", "out_asterisk.txt", FilterConfig(mode="asterisk"))
# 작성자: 홍*동
# 연락처 010-****-5678, gi*****@domain.com

# 무표지 자유 텍스트 문맥 이름 분류기 활성화 (외부 패키지 설치 불필요)
anonymize_file("personal_data.txt", "out_ml.txt", FilterConfig(use_ml=True))
```

## 4. Dependencies

기본 기능(`FilterConfig(use_ml=True)` 추론 포함)은 Python 표준 라이브러리만 사용하며 설치할 외부 패키지가 없습니다. 가중치 재학습 스크립트(`scripts/train_name_ml.py`)를 실행할 때만 선택 의존성 `pip install -e ".[ml]"`(`scikit-learn>=1.7`, BSD-3-Clause License)이 필요합니다.

## 5. Tests

```bash
pip install -e . pytest
pytest
```

테스트 및 문서 사이트 빌드에 사용되는 개발 도구(`pytest`: MIT, `mkdocs`: BSD-2-Clause, `mkdocs-material`: MIT, `mkdocstrings`·`mkdocstrings-python`: ISC)는 모두 허용적 라이선스로 본 프로젝트의 MIT License와 호환됩니다.

## 6. Documentation

* [문서 사이트](https://kimhyunsung0406.github.io/9ood/proposal/)
* [API 문서](https://kimhyunsung0406.github.io/9ood/api/)

## 7. Release

* 현재 배포 버전: `v0.1.0` (`pyproject.toml` 기준 `requires-python = ">=3.10"`, TestPyPI `good-pi-filter` 패키지 등록 완료)
* GitHub Actions(`.github/workflows/test.yml`)에서 Python 3.10 환경으로 `pytest`를 자동 검증하며, `main` 브랜치 병합 시 `.github/workflows/docs.yml`을 통해 GitHub Pages 문서 사이트가 자동 배포됩니다.

## 8. Team

* 김현성 — [KimHyunSung0406](https://github.com/KimHyunSung0406)
* 곽운철 — [guoyunzhe156-coder](https://github.com/guoyunzhe156-coder)
* 배준웅 — [bjw2130](https://github.com/bjw2130)
* 이영재 — [hmmmhm](https://github.com/hmmmhm)
* 차수호 — [ChaSuHo0707](https://github.com/ChaSuHo0707)

### AI 사용

* 본 프로젝트는 초기 문서 구성과 모듈·테스트 초안 작성, 리팩토링 및 문서화 과정에서 AI 도구(`Claude`, `Claude Code`, `Gemini (Antigravity)`, 초기 제안서·문서 틀 작성 시 `ChatGPT`)를 보조적으로 활용했습니다.
* 기능 구현 Pull Request의 `## AI use` 섹션에 사용 도구(`Tool`), 적용 위치(`Where`), 활용 방식(`How`), 작성자가 직접 수정·검증한 내용(`After`)을 기록했으며, 로컬·CI 테스트 통과와 팀원 2인 이상의 코드 리뷰 승인을 거쳐 병합했습니다.

팀 규칙은 [team_rules.md](https://github.com/KimHyunSung0406/9ood/blob/main/docs/team_rules.md)를 참고하세요.

## 9. License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
