from django.contrib import admin

from .models import Order, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 0


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "price", "discount", "archived")
    search_fields = ("name", "description")
    list_filter = ("archived",)
    inlines = [ProductImageInline]


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ("pk", "user", "created_at")
    list_select_related = ("user",)
    filter_horizontal = ("products",)
    exclude = ("receipt",)
