# path links a web address to a view function
from django.urls import path

from . import views

# each path has an address, the view that handles it, and a name
# the name lets templates build links with {% url 'home' %} so links never break
urlpatterns = [
    path("bookings/<str:reference>/support/", views.booking_support, name="booking_support"),
    # the empty address "" is the home page
    path("", views.home, name="home"),
    # <int:package_id> grabs the number from the address and passes it to the view
    path("kits/<int:package_id>/", views.package_detail, name="package_detail"),
    # the checkout page for one kit
    path("kits/<int:package_id>/checkout/", views.checkout, name="checkout"),
    # the view limits this list to the signed-in customer's own purchases
    path("bookings/", views.booking_list, name="booking_list"),
    # <str:reference> grabs the booking reference, which is the code shown on the booking
    path("bookings/<str:reference>/", views.booking_detail, name="booking_detail"),
    # opening the page reviews the refund, only its confirmed post can cancel
    path("bookings/<str:reference>/cancel/", views.booking_cancel, name="booking_cancel"),
    # a collected rental can quote and confirm extra days for the same equipment
    path("bookings/<str:reference>/extend/", views.booking_extend, name="booking_extend"),
]
