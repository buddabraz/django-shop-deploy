from django.core.management.base import BaseCommand
from django.db import transaction

from shopapp.models import Product

DEMO_PRODUCTS = [
    ("Беспроводные наушники", "Лёгкая модель с зарядным футляром.", "5490.00"),
    ("Механическая клавиатура", "Компактная клавиатура с подсветкой.", "7690.00"),
    ("Настольная лампа", "Лампа с регулировкой яркости и цветовой температуры.", "3290.00"),
]


class Command(BaseCommand):
    help = "Наполняет пустой каталог демонстрационными товарами."

    @transaction.atomic
    def handle(self, *args, **options):
        if Product.objects.exists():
            return
        Product.objects.bulk_create(
            Product(name=name, description=description, price=price)
            for name, description, price in DEMO_PRODUCTS
        )
        self.stdout.write(self.style.SUCCESS("Демонстрационный каталог создан."))
