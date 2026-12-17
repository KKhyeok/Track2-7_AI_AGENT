# 문제 2 회원가 수정 리뷰 (review-diff · baseline-2 기준)

결론: **필수 수정 없음.** 변경은 승인 범위 안에 있고 검사는 모두 통과했으며 완료 조건을 채웠다.

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 승인한 수정 파일만 바뀌었나 | 지켰다 | 바뀐 앱 파일 5개(`catalog/pricing.py`(새) · `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `templates/partials/header_extra.html`)가 「수정 파일」 줄과 같다. `bakery/settings.py` · 테스트 · harness · docs · reservations는 그대로다 |
| 기능 | 지킬 기능 | 통과 | `[회귀 테스트] 5개 중 5개 통과`(P1~P5), `[영향 범위] … 테스트가 없는 기능 0개` |
| 요청 | 금액이 화면마다 같고 설정 한 곳만 바꾸면 따라간다 | 충족 | `[재현 테스트] 3개 중 3개 통과`(C1 · G1 · G2) |
| 제약 | 제약 1~4 | 지켰다 | 설정을 읽는 곳은 `catalog/pricing.py` 한 곳, 화면 코드에 할인 숫자 · 끝자리 규칙 없음, 설정값 그대로, 표시 형식 그대로 |

## 필수 수정

없음

## 참고

| 위치 | 내용 |
|---|---|
| `catalog/pricing.py` `discount_rate` | `.get(tier, 0)`은 설정에 없는 등급을 0%로 처리한다(원래 코드는 `[tier]`로 읽어 `KeyError`). 의도된 방어 |
| `catalog/templatetags/member.py` | 목록 필터가 일반 등급이면 정가를 그대로 돌려준다. 계산 결과는 이전과 같다 |

반영 여부: 두 건 모두 문제가 없어 반영하지 않는다. (리뷰어는 `[범위]` 줄과 G1의 15% 값을 따로 돌려 보지 않았다 — `--label after` 출력으로 확인한다.)

---

# 두 번째 리뷰 — code-review 절차(Standards · Spec) · baseline-2 ~ fixed-2

결론: **필수 수정 없음** (Standards 0건 · Spec 0건).

## Standards (CLAUDE.md)

| 항목 | 결과 | 근거 |
|---|---|---|
| 수정 파일 범위 | 지킴 | 코드 변경 5개(`catalog/pricing.py`(새) · `shop_views.py` · `templatetags/member.py` · `context_processors.py` · `header_extra.html`)가 「수정 파일」과 같다. 그 밖의 변경은 `notes/`뿐이다 |
| 건드리지 않을 파일 | 지킴 | `bakery/settings.py` · `catalog/models.py` · `templates/catalog/` · 테스트 · `harness/` · `docs/` · seed · diagnostics는 diff에 없다 |
| 제약 1 · 2 | 지킴 | `MEMBER_DISCOUNT_RATES`는 `catalog/pricing.py:11`에서만 읽고, 화면 코드의 `0.9` · `10%` · `% 10`을 모두 `pricing.member_price`로 바꿨다 |
| 제약 3 · 4 | 지킴 | 설정값 `{"basic": 0, "gold": 10}` 그대로, 금액 표시 · 배너 문구 형식 그대로 |

## Spec (request-2 · rules-2 · CONTRACT-2)

P1 · P2 · P3 · P4와 완료 조건(설정만 바꾸면 다섯 화면이 따라간다)을 모두 충족한다. 검사 출력: `[회귀 테스트] 5개 중 5개 통과` · `[재현 테스트] 3개 중 3개 통과` · `[그 밖의 테스트] 3개 중 3개 통과`.

## 필수 수정

없음

## 참고

| 위치 | 내용 |
|---|---|
| `catalog/shop_views.py` · `catalog/templatetags/member.py` | 가져온 함수 이름 `member_price`와 같은 이름의 템플릿 필터가 따로 있어 읽을 때 헷갈릴 수 있다. 동작에는 문제가 없다 |
| `catalog/context_processors.py:12` | `show_member_price: tier != "basic"`가 뷰에도 같은 식으로 있다. 이번 변경이 만든 것이 아니고 할인 숫자도 아니다 |

반영 여부: 두 건 모두 반영하지 않는다(취향 수준, 범위 밖 변경이 되므로). 직접 확인하지 못한 것(추측): 리뷰어는 `[범위]` 줄과 15%일 때의 화면 값을 따로 돌리지 않았다.
