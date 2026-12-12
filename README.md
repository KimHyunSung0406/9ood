# good_pi_filter

개인 문서를 검토하거나 공유하는 학생, 연구자, 소규모 조직을 위해 `.txt` 및 `.md` 문서 내 개인정보를 자동으로 탐지하고 비식별화하는 Python 패키지입니다.

## 1. What it does

이 Python 패키지는 지정된 문서 형식에서 이름, 이메일 주소, 전화번호, 주민등록번호, 계좌번호 등 지원하는 개인정보를 탐지하고, 사용자가 지정한 문자열로 마스킹하거나 삭제합니다. 개인정보 유형별 처리 건수를 요약하고, 입력 파일은 보존한 채 비식별화된 결과를 새 파일로 저장해 개인 문서를 공유하거나 공개하기 전 검토를 돕습니다.

* **탐지 대상 유형(5종)**: 이름(`NAME`), 이메일(`EMAIL`), 전화번호(`PHONE`), 주민등록번호(`RRN`), 은행명·키워드 문맥 기반 계좌번호(`ACCOUNT`)
* **비식별화 모드(4종)**: 유형별 태그 치환(`tag`, 기본값), 부분 별표 마스킹(`asterisk`), 동일 값 일관 가명화(`pseudonym`), 문자열 삭제(`delete`)
* **이름 탐지 범위 및 한계**: 일반 명사 오탐을 방지하기 위해 기본적으로 라벨(`작성자: 홍길동`), 호칭·직함(`홍길동 님`, `김철수 팀장`), 마크다운 표(`이름`·`담당자` 열) 단서를 기준으로 탐지합니다. 단서가 없는 자유 텍스트 내 인명이나 보호할 고유명사는 `FilterConfig(custom_targets=[...], whitelist=[...])` 설정으로 지정할 수 있으며, 최종 공유 전에는 사용자가 결과 파일을 직접 검토해야 합니다.

## 2. Installation

```bash
pip install -i https://test.pypi.org/simple/ good-pi-filter
```

## 3. Quick start

```python
from good_pi_filter import anonymize_file

result = anonymize_file(
    "personal_data.txt",
    output_path="personal_data_anonymized.txt",
)
print(result.summary)
```

## 4. Dependencies

TODO: 구현에 사용할 외부 패키지와 각 패키지의 라이선스를 확인해 기재합니다.

## 5. Tests

```bash
pip install -e . pytest
pytest
```

테스트 및 문서 사이트 빌드에 사용되는 개발 도구(`pytest`: MIT License, `mkdocs-material`: MIT License, `mkdocstrings`: ISC License)는 모두 본 프로젝트의 MIT License와 호환됩니다.

## 6. Documentation

* [문서 사이트](https://kimhyunsung0406.github.io/9ood/proposal/)
* [API 문서](https://kimhyunsung0406.github.io/9ood/api/)

## 7. Release

* 현재 배포 버전: `v0.1.0` (`Python >= 3.10`, TestPyPI `good-pi-filter` 등록 완료)
* 모든 변경 사항은 GitHub Actions(`test.yml`)에서 `pytest` 자동 검증을 거치며, `main` 브랜치 병합 시 `docs.yml` 워크플로우를 통해 GitHub Pages 문서 사이트가 자동 갱신됩니다.

## 8. Team

* 김현성 — [KimHyunSung0406](https://github.com/KimHyunSung0406)
* 곽운철 — [guoyunzhe156-coder](https://github.com/guoyunzhe156-coder)
* 배준웅 — [bjw2130](https://github.com/bjw2130)
* 이영재 — [hmmmhm](https://github.com/hmmmhm)
* 차수호 — [ChaSuHo0707](https://github.com/ChaSuHo0707)

### AI 사용

* 본 프로젝트는 모듈 초안 작성, 정규식·엣지 케이스 보완, 리팩토링 및 문서화 과정에서 AI 코딩 도구(Claude, Antigravity, ChatGPT 등)를 보조적으로 활용했습니다.
* 모든 Pull Request의 `## AI use` 섹션에 사용 모델(`Tool`), 적용 범위(`Where`), 활용 방식(`How`), 작성자가 직접 수정·검증한 내용(`After`)을 명시했으며, 로컬·CI 테스트 통과와 팀원 2인 이상의 코드 리뷰 승인을 거쳐 병합했습니다.

팀 규칙은 [team_rules.md](https://github.com/KimHyunSung0406/9ood/blob/main/docs/team_rules.md)를 참고하세요.

## 9. License

This project is licensed under the MIT License. See the [LICENSE](LICENSE) file for details.
