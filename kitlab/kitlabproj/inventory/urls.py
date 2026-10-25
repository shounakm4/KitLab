from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views

app_name = "inventory"

urlpatterns = [
    path("", views.dashboard, name="dashboard"),
    path("login/", LoginView.as_view(
        template_name="inventory/login.html", next_page="inventory:dashboard"
    ), name="login"),
    path("logout/", LogoutView.as_view(next_page="inventory:login"), name="logout"),
    path("shop/edit/", views.shop_edit, name="shop_edit"),
    path("types/add/", views.type_edit, name="type_add"),
    path("types/<int:pk>/edit/", views.type_edit, name="type_edit"),
    path("units/add/", views.unit_edit, name="unit_add"),
    path("units/<int:pk>/edit/", views.unit_edit, name="unit_edit"),
]
