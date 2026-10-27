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
from .accounts import views as account_views
from .accounts import partner_views

urlpatterns = [
    path("employee/partners/", partner_views.review_list, name="partner_review_list"),
    path("employee/partners/<int:shop_id>/", partner_views.review_detail, name="partner_review_detail"),
    path("accounts/", include("kitlabproj.accounts.urls")),
    path("employee/", account_views.employee, name="employee_workspace"),
    path('admin/', admin.site.urls),
    path('partner/', include('inventory.urls')),
    path('', include('storefront.urls')),
]
