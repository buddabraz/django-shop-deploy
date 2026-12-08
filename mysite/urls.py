from django.contrib import admin
from django.contrib.auth.views import LoginView, LogoutView
from django.contrib.sitemaps.views import sitemap
from django.urls import include, path
from django.views.generic import RedirectView

from .sitemaps import ProductSitemap

urlpatterns = [
    path("", RedirectView.as_view(pattern_name="shopapp:index"), name="home"),
    path("admin/", admin.site.urls),
    path("login/", LoginView.as_view(), name="shop_login"),
    path("logout/", LogoutView.as_view(), name="shop_logout"),
    path("shop/", include("shopapp.urls")),
    path("sitemap.xml", sitemap, {"sitemaps": {"products": ProductSitemap}}, name="sitemap"),
]
