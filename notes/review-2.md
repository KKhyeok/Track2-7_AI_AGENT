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
