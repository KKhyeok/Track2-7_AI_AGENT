"""상품 카탈로그: 종류 · 재료 · 매장 · 상품 · 재고 · 리뷰."""

from decimal import ROUND_HALF_UP, Decimal

from django.db import models
from django.db.models import Count, Prefetch, Sum


class Category(models.Model):
    """상품 종류(케이크, 식빵 ...). display_order 순서로 목록에 나온다."""

    name = models.CharField(max_length=50)
    slug = models.SlugField(unique=True)
    display_order = models.PositiveIntegerField()

    class Meta:
        ordering = ["display_order"]

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Store(models.Model):
    """매장. is_open=False는 휴업 중인 매장(재고가 있어도 팔 수 없다)."""

    name = models.CharField(max_length=50, unique=True)
    is_open = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class ProductQuerySet(models.QuerySet):
    def for_list(self):
        """목록처럼 많은 상품의 종류 · 재료 · 재고 · 리뷰를 읽을 때, 상품마다 따로 조회하지 않고 한 번씩 묶어서 가져온다.

        아래 prefetched_* 값이 있으면 Product의 ingredient_names · stock_total · rating_summary가 그 값으로 계산한다.
        요청마다 새로 가져오므로 재고 · 리뷰가 바뀌면 다음 요청에 바로 보인다.
        """
        return self.select_related("category").prefetch_related(
            Prefetch(
                "ingredients",
                queryset=Ingredient.objects.order_by("name"),
                to_attr="prefetched_ingredients",
            ),
            Prefetch(
                "stocks",
                queryset=Stock.objects.filter(store__is_open=True),
                to_attr="prefetched_open_stocks",
            ),
            Prefetch(
                "reviews",
                queryset=Review.objects.filter(is_hidden=False),
                to_attr="prefetched_visible_reviews",
            ),
        )


class Product(models.Model):
    name = models.CharField(max_length=100)
    slug = models.SlugField(unique=True)
    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name="products")
    price = models.PositiveIntegerField(help_text="정가(원)")
    is_active = models.BooleanField(default=True, help_text="False면 판매 중지")
    ingredients = models.ManyToManyField(Ingredient, related_name="products", blank=True)

    objects = ProductQuerySet.as_manager()

    def __str__(self):
        return self.name

    @property
    def ingredient_names(self):
        """재료 이름을 가나다순으로 최대 3개, 나머지는 '외 N개'로 줄인다. (요구사항 R3)"""
        if hasattr(self, "prefetched_ingredients"):  # for_list()로 묶어 가져온 목록(이미 가나다순)
            names = [i.name for i in self.prefetched_ingredients]
        else:
            names = [i.name for i in self.ingredients.order_by("name")]
        if len(names) <= 3:
            return ", ".join(names)
        return f"{', '.join(names[:3])} 외 {len(names) - 3}개"

    @property
    def stock_total(self):
        """영업 중인 매장의 재고만 더한다. 휴업 매장 재고는 팔 수 없으므로 빼야 한다. (요구사항 R4)"""
        if hasattr(self, "prefetched_open_stocks"):  # for_list()로 묶어 가져온, 영업 중인 매장의 재고
            return sum(stock.quantity for stock in self.prefetched_open_stocks)
        total = self.stocks.filter(store__is_open=True).aggregate(total=Sum("quantity"))["total"]
        return total or 0

    @property
    def rating_summary(self):
        """숨김 리뷰를 뺀 평균 별점을 소수 첫째 자리까지(둘째 자리에서 반올림) 보여 준다. (요구사항 R5)"""
        if hasattr(self, "prefetched_visible_reviews"):  # for_list()로 묶어 가져온, 숨기지 않은 리뷰
            ratings = [review.rating for review in self.prefetched_visible_reviews]
            agg = {"total": sum(ratings), "count": len(ratings)}
        else:
            agg = self.reviews.filter(is_hidden=False).aggregate(total=Sum("rating"), count=Count("id"))
        if not agg["count"]:
            return "리뷰 없음"
        average = (Decimal(agg["total"]) / Decimal(agg["count"])).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
        return f"{average} ({agg['count']})"


class Stock(models.Model):
    store = models.ForeignKey(Store, on_delete=models.CASCADE, related_name="stocks")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="stocks")
    quantity = models.PositiveIntegerField()

    class Meta:
        constraints = [models.UniqueConstraint(fields=["store", "product"], name="unique_stock_per_store")]


class Review(models.Model):
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="reviews")
    rating = models.PositiveSmallIntegerField(help_text="1~5")
    body = models.CharField(max_length=200, blank=True)
    is_hidden = models.BooleanField(default=False, help_text="True면 운영자가 숨긴 리뷰(평균에서 뺀다)")


class Order(models.Model):
    """주문. 회원 등급과 주문 금액(원)을 저장한다."""

    tier = models.CharField(max_length=10, help_text="주문할 때의 회원 등급(basic/gold)")
    total = models.PositiveIntegerField(help_text="주문 금액(원)")
    created_at = models.DateTimeField(auto_now_add=True)


class OrderLine(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="lines")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="order_lines")
    quantity = models.PositiveIntegerField()
    unit_price = models.PositiveIntegerField(help_text="주문할 때 적용한 단가(원)")
    line_total = models.PositiveIntegerField()
