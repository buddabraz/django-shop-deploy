from io import BytesIO
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import RequestFactory, TestCase
from django.urls import reverse

from PIL import Image

from shopapp.models import Order, Product, ProductImage
from shopapp.views import UserOrdersExportView, UserOrdersListView


class ProductCreateViewTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.manager = User.objects.create_superuser(username="manager")
        cls.customer = User.objects.create_user(username="customer")

    def setUp(self):
        self.product_name = "Sample product"

    def test_create_product(self):
        self.client.force_login(self.manager)
        response = self.client.post(
            reverse('shopapp:product_create'),
            {

                "name": self.product_name,
                "price": "123.45",
                "description": "product description",
                "discount": 10,
            }
        )
        self.assertRedirects(response, reverse('shopapp:products_list'))
        self.assertTrue(
            Product.objects.filter(name=self.product_name).exists()
        )

    def test_customer_cannot_modify_catalog(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.post(reverse("shopapp:product_create")).status_code, 403)
        self.assertEqual(self.client.post("/shop/api/products/", {}).status_code, 405)

    def test_every_image_is_validated_before_product_update(self):
        self.client.force_login(self.manager)
        product = Product.objects.create(name="Original", price=10)
        url = reverse("shopapp:product_update", args=[product.pk])
        image = BytesIO()
        Image.new("RGB", (2, 2)).save(image, format="PNG")
        fields = {"name": "Updated", "price": "10.00", "discount": 0}
        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            response = self.client.post(url, {
                **fields,
                "images": [
                    SimpleUploadedFile("invalid.png", b"not an image", "image/png"),
                    SimpleUploadedFile("valid.png", image.getvalue(), "image/png"),
                ],
            })
            self.assertTrue(response.context["form"].has_error("images", "invalid_image"))
            product.refresh_from_db()
            self.assertEqual(product.name, "Original")
            self.assertFalse(ProductImage.objects.exists())
            response = self.client.post(url, {
                **fields,
                "images": [
                    SimpleUploadedFile(name, image.getvalue(), "image/png")
                    for name in ("first.png", "second.png")
                ],
            })
            self.assertRedirects(response, reverse("shopapp:product_details", args=[product.pk]))
            self.assertEqual(product.images.count(), 2)


class ProductDetailsTestCase(TestCase):

    @classmethod
    def setUpTestData(cls):
        cls.product = Product.objects.create(name="Best Product")

    def test_get_product(self):
        response = self.client.get(
            reverse(
                'shopapp:product_details',
                kwargs={"pk": self.product.pk},
            ),
        )
        self.assertEqual(response.status_code, 200)

    def test_get_product_and_check_links(self):
        response = self.client.get(
            reverse(
                'shopapp:product_details',
                kwargs={"pk": self.product.pk},
            ),
        )
        self.assertContains(response, self.product.name)


class ProductsListTestCase(TestCase):
    fixtures = [
        'products-fixture.json',
    ]

    def test_products(self):
        response = self.client.get(reverse('shopapp:products_list'))
        self.assertEqual(
            [p.pk for p in response.context["products"]],
            list(Product.objects.filter(archived=False).values_list("pk", flat=True)),
        )
        self.assertTemplateUsed(response, 'shopapp/products-list.html')


class OrdersListViewTestCase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = User.objects.create_user(username="test", password="test")

    def setUp(self):
        self.client.force_login(self.user)

    def test_orders_view(self):
        response = self.client.get(reverse('shopapp:orders_list'))
        self.assertContains(response, 'Orders')

    def test_orders_view_not_authenticated(self):
        self.client.logout()
        response = self.client.get(reverse('shopapp:orders_list'))
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse(settings.LOGIN_URL), response.url)


class ProductsExportViewTestCase(TestCase):
    fixtures = [
        'products-fixture.json',
    ]

    def test_get_products_view(self):
        response = self.client.get(reverse('shopapp:products-export'))
        self.assertEqual(response.status_code, 200)
        products = Product.objects.filter(archived=False).order_by('pk')
        expected_data = [
            {
                "pk": product.pk,
                "name": product.name,
                "price": str(product.price),
                "archived": product.archived,
            }
            for product in products
        ]
        products_data = response.json()
        self.assertEqual(
            products_data["products"],
            expected_data,
        )


class UserOrdersCacheTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.viewer = User.objects.create_superuser(username="viewer")
        cls.owner = User.objects.create_user(username="owner", first_name="Alex")
        cls.other_owner = User.objects.create_user(username="other")
        cls.empty_owner = User.objects.create_user(username="empty")
        cls.first_order = Order.objects.create(user=cls.owner)
        cls.second_order = Order.objects.create(user=cls.owner)
        cls.other_order = Order.objects.create(user=cls.other_owner)
        cls.product = Product.objects.create(name="First owner's product")
        cls.first_order.products.add(cls.product)
        cls.other_order.products.add(Product.objects.create(name="Other owner's product"))

    def setUp(self):
        cache.clear()
        self.addCleanup(cache.clear)
        self.client.force_login(self.viewer)

    def test_both_routes_require_login(self):
        self.client.logout()
        for route in ("user_orders_list", "user_orders_export"):
            with self.subTest(route=route):
                url = reverse(f"shopapp:{route}", args=[self.owner.pk])
                response = self.client.get(url)
                self.assertRedirects(
                    response, f"{reverse(settings.LOGIN_URL)}?next={url}", fetch_redirect_response=False
                )

    def test_missing_user_returns_404(self):
        for route in ("user_orders_list", "user_orders_export"):
            with self.subTest(route=route):
                url = reverse(f"shopapp:{route}", args=[self.empty_owner.pk + 1])
                self.assertEqual(self.client.get(url).status_code, 404)

    def test_order_fragment_is_owner_specific_and_owner_name_stays_fresh(self):
        url = reverse("shopapp:user_orders_list", args=[self.owner.pk])
        response = self.client.get(url)
        self.assertContains(response, "Пользователь Alex выполнил следующие заказы")
        self.assertContains(response, "First owner&#x27;s product")
        self.assertNotContains(response, "Other owner&#x27;s product")

        User.objects.filter(pk=self.owner.pk).update(first_name="Robin")
        Product.objects.filter(pk=self.product.pk).update(name="Renamed product")
        request = RequestFactory().get(url)
        request.user = self.viewer
        with self.assertNumQueries(2):
            cached = UserOrdersListView.as_view()(request, user_id=self.owner.pk).render()
        self.assertContains(cached, "Пользователь Robin выполнил следующие заказы")
        self.assertContains(cached, "First owner&#x27;s product")
        self.assertNotContains(cached, "Renamed product")

        other_url = reverse("shopapp:user_orders_list", args=[self.other_owner.pk])
        response = self.client.get(other_url)
        self.assertContains(response, "Other owner&#x27;s product")
        self.assertNotContains(response, "First owner&#x27;s product")

    def test_empty_list_displays_owner_name(self):
        url = reverse("shopapp:user_orders_list", args=[self.empty_owner.pk])
        self.assertContains(self.client.get(url), "У пользователя empty ещё нет заказов")

    def test_export_filters_by_owner_and_sorts_by_primary_key(self):
        url = reverse("shopapp:user_orders_export", args=[self.owner.pk])
        orders = self.client.get(url).json()["orders"]
        self.assertEqual(
            [order["pk"] for order in orders],
            [self.first_order.pk, self.second_order.pk],
        )
        self.assertEqual(orders[0]["user"], self.owner.pk)
        self.assertEqual(orders[0]["products"], [self.product.pk])
        other_url = reverse("shopapp:user_orders_export", args=[self.other_owner.pk])
        self.assertEqual(
            [order["pk"] for order in self.client.get(other_url).json()["orders"]],
            [self.other_order.pk],
        )

    def test_cached_export_uses_no_queries_even_for_empty_orders(self):
        for owner, order_count in ((self.owner, 2), (self.empty_owner, 0)):
            with self.subTest(owner=owner.username):
                url = reverse("shopapp:user_orders_export", args=[owner.pk])
                expected = self.client.get(url)
                self.assertEqual(expected.status_code, 200)
                self.assertEqual(len(expected.json()["orders"]), order_count)
                request = RequestFactory().get(url)
                request.user = self.viewer
                with self.assertNumQueries(0):
                    cached = UserOrdersExportView.as_view()(request, user_id=owner.pk)
                self.assertEqual(cached.content, expected.content)

    def test_customer_cannot_read_another_users_orders(self):
        self.client.force_login(self.owner)
        for route in ("user_orders_list", "user_orders_export"):
            url = reverse(f"shopapp:{route}", args=[self.other_owner.pk])
            self.assertEqual(self.client.get(url).status_code, 403)
        other_order = reverse("shopapp:order_details", args=[self.other_order.pk])
        self.assertEqual(self.client.get(other_order).status_code, 404)
