# send each public, customer, partner and employee address to the right application
"""
URL configuration for kitlabproj project.

The `urlpatterns` list routes URLs to views. For more information please see:
    https://docs.djangoproject.com/en/5.2/topics/http/urls/
Examples:
Function views
    1. Add an import:  from my_app import views
    2. Add a URL to urlpatterns:  path('', views.home, name='home')
Class-based views
    1. Add an import:  from other_app.views import Home
    2. Add a URL to urlpatterns:  path('', Home.as_view(), name='home')
Including another URLconf
    1. Import the include() function: from django.urls import include, path
    2. Add a URL to urlpatterns:  path('blog/', include('blog.urls'))
"""
from django.contrib import admin
from django.urls import include, path
from accounts import views as account_views
from accounts import partner_views, platform_views, support_views

urlpatterns = [
    path("employee/support/", support_views.support_list, name="employee_support_list"),
    path("employee/support/<int:case_id>/", support_views.support_detail, name="employee_support_detail"),
    path("employee/listings/", platform_views.listing_list, name="employee_listing_list"),
    path("employee/listings/<int:package_id>/", platform_views.listing_detail, name="employee_listing_detail"),
    path("employee/bookings/<str:reference>/cancel/", platform_views.booking_cancel, name="employee_booking_cancel"),
    path("employee/bookings/", platform_views.booking_list, name="employee_booking_list"),
    path("employee/bookings/<str:reference>/", platform_views.booking_detail, name="employee_booking_detail"),
    path("employee/finance/", platform_views.finance, name="employee_finance"),
    path("employee/partners/", partner_views.review_list, name="partner_review_list"),
    path("employee/partners/<int:shop_id>/", partner_views.review_detail, name="partner_review_detail"),
    path("accounts/", include("accounts.urls")),
    path("employee/", account_views.employee, name="employee_workspace"),
    path('admin/', admin.site.urls),
    path('partner/', include('inventory.urls')),
    path('', include('storefront.urls')),
]
