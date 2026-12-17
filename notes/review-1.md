# 문제 1 상품 목록 수정 리뷰 (review-diff · baseline-1 기준)

결론: **필수 수정 없음.** 바뀐 파일은 승인 범위 안이고, 지킬 기능 8개와 재현 테스트가 모두 통과한다.

| 구분 | 항목 | 결과 | 근거 |
|---|---|---|---|
| 범위 | 승인한 수정 파일만 바뀌었나 | 지켰다 | `git status`에 `catalog/models.py` · `catalog/views.py`만 수정으로 나온다. 승인한 수정 파일 줄과 같다 |
| 범위 | 테스트 · harness · 템플릿 · seed · diagnostics | 바뀌지 않았다 | `git diff baseline-1 --stat` 파일 2개(+41/-4) |
| 기능 | 지킬 기능 | 통과 | `[회귀 테스트] 8개 중 8개 통과` · `[영향 범위] … 테스트가 없는 기능 0개` |
| 요청 | 상품이 늘어도 쿼리 수가 늘지 않는다 | 충족 | `[재현 테스트] 1개 중 1개 통과` |
| 요청 | 보이는 값과 형식이 R1~R7 그대로다 | 충족 | 규칙별 회귀 테스트(R1~R8) 통과 |
| 제약 | 제약 1(한 화면에 모두) · 제약 2(저장해 두지 않음) | 지켰다 | diff에 페이지 나누기 · 캐시가 없다. prefetch는 요청마다 새로 조회한다 |

## 필수 수정

없음

## 참고

| 파일 | 내용 |
|---|---|
| `catalog/models.py` (`objects = ProductQuerySet.as_manager()`) | 기본 매니저를 바꿨지만 기존 `Product.objects.filter(...)` 호출은 그대로 동작한다. 다른 앱이 `Product.objects`의 특수 동작에 기대는지는 보지 않았다(추측: 영향 없음) |
| `catalog/models.py` (`prefetched_ingredients`) | 가나다순 정렬을 `for_list()`의 `order_by("name")`에 맡긴다. 이 속성을 따로 채우는 코드가 생기면 정렬이 빠질 수 있다. 지금은 `for_list()`만 채운다 |

반영 여부: 두 건 모두 지금은 문제가 없어 반영하지 않는다.
