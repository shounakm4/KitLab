# connect account page addresses to their view functions
from django.contrib.auth.views import LoginView, LogoutView
from django.urls import path

from . import views, partner_views


app_name = "accounts"
# keeps registration, sign-in and partner application addresses together
urlpatterns = [
    path("partner/", partner_views.application_status, name="application_status"),
    path("partner/apply/", partner_views.application_edit, name="application_edit"),
    path("register/", views.register, name="register"),
    path("login/", LoginView.as_view(template_name="accounts/login.html"), name="login"),
    path("logout/", LogoutView.as_view(), name="logout"),
    path("", views.workspace, name="workspace"),
]
