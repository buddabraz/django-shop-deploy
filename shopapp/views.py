from django.contrib.auth import get_user_model
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.core.cache import cache
from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.http import HttpResponseRedirect, JsonResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse_lazy
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.cache import never_cache
from django.views.generic import CreateView, DeleteView, DetailView, ListView, UpdateView
from django_filters.rest_framework import DjangoFilterBackend
from rest_framework.filters import OrderingFilter, SearchFilter
from rest_framework.viewsets import ReadOnlyModelViewSet

from .forms import ProductForm
from .models import Order, Product, ProductImage
from .serializers import OrderSerializer, ProductSerializer

ORDER_CACHE_TIMEOUT = 5 * 60


class ProductViewSet(ReadOnlyModelViewSet):
    queryset = Product.objects.filter(archived=False)
    serializer_class = ProductSerializer
    filter_backends = [SearchFilter, DjangoFilterBackend, OrderingFilter]
    search_fields = ["name", "description"]
    filterset_fields = ["name", "price", "discount"]
    ordering_fields = ["name", "price", "discount"]


class ProductsListView(ListView):
    template_name = "shopapp/products-list.html"
    context_object_name = "products"
    queryset = Product.objects.filter(archived=False)


class ProductDetailsView(DetailView):
    template_name = "shopapp/products-details.html"
    queryset = Product.objects.filter(archived=False).prefetch_related("images")


class ProductCreateView(PermissionRequiredMixin, CreateView):
    permission_required = "shopapp.add_product"
    model = Product
    fields = ("name", "price", "description", "discount", "preview")
    success_url = reverse_lazy("shopapp:products_list")


class ProductUpdateView(PermissionRequiredMixin, UpdateView):
    permission_required = "shopapp.change_product"
    model = Product
    template_name_suffix = "_update_form"
    form_class = ProductForm

    def get_success_url(self):
        return reverse_lazy("shopapp:product_details", args=[self.object.pk])

    @transaction.atomic
    def form_valid(self, form):
        response = super().form_valid(form)
        for image in form.cleaned_data["images"]:
            ProductImage.objects.create(product=self.object, image=image)
        return response


class ProductDeleteView(PermissionRequiredMixin, DeleteView):
    permission_required = "shopapp.delete_product"
    model = Product
    success_url = reverse_lazy("shopapp:products_list")

    def form_valid(self, form):
        self.object.archived = True
        self.object.save(update_fields=["archived"])
        return HttpResponseRedirect(self.get_success_url())


class OrderAccessMixin(LoginRequiredMixin):
    def dispatch(self, request, *args, **kwargs):
        owner_id = kwargs.get("user_id")
        if (
            request.user.is_authenticated
            and owner_id is not None
            and owner_id != request.user.pk
            and not request.user.has_perm("shopapp.view_order")
        ):
            raise PermissionDenied
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        orders = Order.objects.select_related("user").prefetch_related("products")
        if not self.request.user.has_perm("shopapp.view_order"):
            orders = orders.filter(user=self.request.user)
        return orders


@method_decorator(never_cache, name="dispatch")
class OrdersListView(OrderAccessMixin, ListView):
    pass


@method_decorator(never_cache, name="dispatch")
class OrderDetailView(OrderAccessMixin, DetailView):
    pass


@method_decorator(never_cache, name="dispatch")
class UserOrdersListView(OrderAccessMixin, ListView):
    template_name = "shopapp/user_orders_list.html"

    def get_queryset(self):
        self.owner = get_object_or_404(get_user_model(), pk=self.kwargs["user_id"])
        return self.owner.order_set.order_by("pk").prefetch_related("products")

    def get_context_data(self, **kwargs):
        return super().get_context_data(
            owner=self.owner, order_cache_timeout=ORDER_CACHE_TIMEOUT, **kwargs
        )


@method_decorator(never_cache, name="dispatch")
class UserOrdersExportView(OrderAccessMixin, View):
    def get(self, request, user_id):
        cache_key = f"shopapp:user-orders-export:{user_id}"
        orders_data = cache.get(cache_key)
        if orders_data is None:
            owner = get_object_or_404(get_user_model(), pk=user_id)
            orders = owner.order_set.order_by("pk").prefetch_related("products")
            orders_data = list(OrderSerializer(orders, many=True).data)
            cache.set(cache_key, orders_data, timeout=ORDER_CACHE_TIMEOUT)

        return JsonResponse({"orders": orders_data})


class ProductsDataExportView(View):
    def get(self, request):
        products = Product.objects.filter(archived=False).order_by("pk")
        return JsonResponse(
            {"products": list(products.values("pk", "name", "price", "archived"))}
        )
