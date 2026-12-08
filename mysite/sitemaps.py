from django.contrib.sitemaps import Sitemap
from django.urls import reverse

from shopapp.models import Product


class ProductSitemap(Sitemap):
    def items(self):
        return Product.objects.filter(archived=False)

    def location(self, product):
        return reverse("shopapp:product_details", args=[product.pk])
