# connect partner inventory and handover addresses to their view functions
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views, support_views

app_name = "inventory"

# connect partner page addresses to their view functions
urlpatterns = [
    path("bookings/<str:reference>/cancel/", support_views.booking_cancel, name="partner_booking_cancel"),
    path("support/", support_views.support_list, name="partner_support_list"),
    path("support/<int:case_id>/", support_views.support_detail, name="partner_support_detail"),
    path("earnings/", views.partner_earnings, name="partner_earnings"),
    path("bookings/<str:reference>/complete/", views.partner_complete, name="partner_complete"),
    path("bookings/<str:reference>/collect/", views.partner_collect, name="partner_collect"),
    path("bookings/<str:reference>/return/", views.partner_return, name="partner_return"),
    # booking lists and exact packing details
    path("bookings/", views.partner_bookings, name="partner_bookings"),
    path("bookings/<str:reference>/", views.partner_packing, name="partner_packing"),
    path("", views.dashboard, name="dashboard"),
    path("login/", LoginView.as_view(
        template_name="inventory/login.html", next_page="inventory:dashboard"
    ), name="login"),
    path("logout/", LogoutView.as_view(next_page="inventory:login"), name="logout"),
    # shop details, equipment types and physical items
    path("shop/edit/", views.shop_edit, name="shop_edit"),
    path("types/add/", views.type_edit, name="type_add"),
    path("types/<int:pk>/edit/", views.type_edit, name="type_edit"),
    path("units/add/", views.unit_edit, name="unit_add"),
    path("units/<int:pk>/edit/", views.unit_edit, name="unit_edit"),
    path("units/<int:pk>/maintenance/", views.unit_maintenance, name="unit_maintenance"),
    # kits, component quantities and optional extras
    path("kits/add/", views.package_edit, name="package_add"),
    path("kits/<int:pk>/", views.package_manage, name="package_manage"),
    path("kits/<int:pk>/edit/", views.package_edit, name="package_edit"),
    path("kits/<int:pk>/publication/", views.package_publication, name="package_publication"),
    path("kits/<int:pk>/addons/", views.package_addons, name="package_addons"),
    path("kits/<int:package_pk>/components/add/", views.component_edit, name="component_add"),
    path("kits/<int:package_pk>/components/<int:pk>/edit/", views.component_edit, name="component_edit"),
    path("kits/<int:package_pk>/components/<int:pk>/remove/", views.component_remove, name="component_remove"),
    path("addons/add/", views.addon_edit, name="addon_add"),
    path("addons/<int:pk>/edit/", views.addon_edit, name="addon_edit"),
]
