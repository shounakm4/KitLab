# handle partner pages while keeping every record inside the signed-in owners shop
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_http_methods

from storefront.forms import QuoteForm, CompletionForm

from .forms import (AddOnForm, EquipmentTypeForm, EquipmentUnitForm, HISTORY_PROTECTION,
                    PackageAddOnsForm, PackageComponentForm, PackageForm, ShopForm)
from .models import AddOn, EquipmentType, EquipmentUnit, Package, PackageAddOn, PackageComponent, Shop
from .services import check_availability
from .partner_review import update_shop_details


# find the shop owned by the signed-in user
def _owner_shop(request):
    # A trusted shop-owner relationship grants access, not a posted role or shop ID.
    return Shop.objects.filter(owner=request.user).first()


# show an access message when the user has no shop
def _no_shop(request):
    return render(request, "inventory/no_shop.html", status=403)


# show this shop's equipment, kits and extras
@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def dashboard(request):
    from .rental_status import units_with_rental_status
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    return render(request, "inventory/dashboard.html", {
        "shop": shop,
        "equipment_types": shop.equipment_types.all(),
        "units": units_with_rental_status(shop),
        "packages": shop.packages.all(),
        "addons": shop.addons.select_related("equipment_type").all(),
    })


# check and save changes to the owner's shop
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def shop_edit(request):
    # save owner edits through the version check so earlier review forms become stale
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    form = ShopForm(request.POST if request.method == "POST" else None, instance=shop)
    if request.method == "POST" and form.is_valid():
        try:
            update_shop_details(request.user, shop.pk, form.cleaned_data, shop.review_revision)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("inventory:dashboard")
    return render(request, "inventory/edit.html", {
        "form": form, "title": "Edit shop", "shop": shop,
        "explanation": "Update your shop and collection details. Approval is managed by the platform team.",
    })


# add or edit an equipment type in this shop
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def type_edit(request, pk=None):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    equipment_type = (get_object_or_404(EquipmentType, pk=pk, shop=shop)
                      if pk is not None else EquipmentType(shop=shop))
    form = EquipmentTypeForm(
        request.POST if request.method == "POST" else None, instance=equipment_type
    )
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("inventory:dashboard")
    return render(request, "inventory/edit.html", {
        "form": form, "title": "Edit equipment type" if pk else "Add equipment type", "shop": shop,
        "explanation": "A type describes equipment, such as a projector. Add each physical item separately as a unit.",
    })


# add or edit one physical item in this shop
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def unit_edit(request, pk=None):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    unit = (get_object_or_404(EquipmentUnit, pk=pk, shop=shop)
            if pk is not None else EquipmentUnit(shop=shop))
    form = EquipmentUnitForm(
        request.POST if request.method == "POST" else None, instance=unit, shop=shop
    )
    if request.method == "POST" and form.is_valid():
        try:
            # The DB constraint also rejects simultaneous duplicate-code saves.
            # This is not booking reservation/concurrency protection.
            with transaction.atomic():
                # edit only these details so an older form cannot undo maintenance
                if pk is None:
                    form.save()
                else:
                    form.instance.save(update_fields=["code", "notes"])
        except IntegrityError:
            duplicates = EquipmentUnit.objects.filter(shop=shop, code=form.cleaned_data["code"])
            if unit.pk:
                duplicates = duplicates.exclude(pk=unit.pk)
            if not duplicates.exists():
                raise
            form.add_error("code", "This unit code is already used by your shop.")
        else:
            return redirect("inventory:dashboard")
    return render(request, "inventory/edit.html", {
        "form": form, "title": "Edit physical unit" if pk else "Add physical unit", "shop": shop,
        "explanation": "Each unit is one physical item. Its equipment type is fixed after creation. Use Maintenance and repair to record condition changes with a reason.",
    })


# save valid catalogue changes together or show the error
def _save_catalogue_form(form):
    # return model/constraint errors to the page without a partially saved record.
    # save only the owner-editable fields so an older form cannot undo a platform hide
    try:
        with transaction.atomic():
            if isinstance(form, PackageForm) and form.instance.pk:
                package = form.save(commit=False)
                # owner edits must not write an older platform visibility value.
                package.save(update_fields=form.Meta.fields)
                form.save_m2m()
            else:
                form.save()
    except ValidationError as error:
        form.add_error(None, error)
    except IntegrityError:
        form.add_error(None, "This record conflicts with an existing entry. Reload and check your changes.")
    else:
        return True
    return False


# create a draft kit or edit its details
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def package_edit(request, pk=None):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=pk, shop=shop) if pk else Package(shop=shop)
    form = PackageForm(request.POST if request.method == "POST" else None, shop=shop, instance=package)
    if request.method == "POST" and form.is_valid() and _save_catalogue_form(form):
        return redirect("inventory:package_manage", pk=package.pk)
    return render(request, "inventory/edit.html", {
        "shop": shop, "form": form, "title": "Edit kit" if pk else "Create draft kit",
        "back_url": reverse("inventory:package_manage", args=[pk]) if pk else reverse("inventory:dashboard"),
        "explanation": HISTORY_PROTECTION if pk and package.bookings.exists() else
            "Save the kit's daily price and details, then add equipment requirements before publishing.",
    })


# gather kit details and check stock for the chosen dates
def _package_context(request, package):
    form = QuoteForm(request.GET if any(key in request.GET for key in ["start", "end", "addon"]) else None,
                     package=package)
    form.fields["addon"].label = "Optional add-ons"
    result = None
    choices = []
    if form.is_bound and form.is_valid():
        result = check_availability(package, form.cleaned_data["start"], form.cleaned_data["end"],
                                    form.cleaned_data["addon"])
        for unit_ids in result["unit_ids_by_type"].values():
            units = EquipmentUnit.objects.filter(pk__in=unit_ids, shop=package.shop).select_related("equipment_type").order_by("pk")
            choices.append({"units": units})
    return {
        "shop": package.shop, "package": package,
        "components": package.components.select_related("equipment_type").all(),
        "addons": package.addons.select_related("equipment_type").all(),
        "history_protected": package.bookings.exists(),
        "form": form, "availability": result, "unit_choices": choices,
    }


# show the owner's kit management page
@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def package_manage(request, pk):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=pk, shop=shop)
    return render(request, "inventory/package_manage.html", _package_context(request, package))


# publish or unpublish the kit after checking its rules
@login_required(login_url="inventory:login")
@require_http_methods(["POST"])
def package_publication(request, pk):
    # publishing belongs to the owner, hiding belongs to the platform
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=pk, shop=shop)
    error = "Choose Publish or Unpublish."
    action = request.POST.get("action")
    if action in ["publish", "unpublish"]:
        package.is_published = action == "publish"
        try:
            package.save(update_fields=["is_published"])  # preserves platform visibility.
        except ValidationError as validation:
            error = " ".join(validation.messages)
            package.refresh_from_db()
        else:
            return redirect("inventory:package_manage", pk=pk)
    context = _package_context(request, package)
    context["publication_error"] = error
    return render(request, "inventory/package_manage.html", context)


# set the equipment type and quantity needed by a kit
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def component_edit(request, package_pk, pk=None):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=package_pk, shop=shop)
    component = get_object_or_404(PackageComponent, pk=pk, package=package) if pk else PackageComponent(package=package)
    form = PackageComponentForm(request.POST if request.method == "POST" else None,
                                package=package, instance=component)
    if request.method == "POST" and form.is_valid() and _save_catalogue_form(form):
        return redirect("inventory:package_manage", pk=package.pk)
    return render(request, "inventory/edit.html", {
        "shop": shop, "form": form, "title": "Edit component" if pk else "Add component",
        "back_url": reverse("inventory:package_manage", args=[package.pk]),
        "explanation": "Choose equipment from your shop. Kits share physical stock; this quantity is a requirement, not a separate stock counter.",
    })


# remove a requirement only when booking history allows it
@login_required(login_url="inventory:login")
@require_http_methods(["POST"])
def component_remove(request, package_pk, pk):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=package_pk, shop=shop)
    component = get_object_or_404(PackageComponent, pk=pk, package=package)
    error = None
    if package.bookings.exists():
        error = HISTORY_PROTECTION
    elif package.is_published and package.components.count() == 1:
        error = "Unpublish this kit before removing its last component."
    if error:
        context = _package_context(request, package)
        context["publication_error"] = error
        return render(request, "inventory/package_manage.html", context)
    component.delete()
    return redirect("inventory:package_manage", pk=package.pk)


# create or edit an optional extra for this shop
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def addon_edit(request, pk=None):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    addon = get_object_or_404(AddOn, pk=pk, shop=shop) if pk else AddOn(shop=shop)
    form = AddOnForm(request.POST if request.method == "POST" else None, shop=shop, instance=addon)
    if request.method == "POST" and form.is_valid() and _save_catalogue_form(form):
        return redirect("inventory:dashboard")
    return render(request, "inventory/edit.html", {
        "shop": shop, "form": form, "title": "Edit add-on" if pk else "Create add-on",
        "explanation": "Set the physical quantity and daily price for one optional extra. Allow it on individual kits from their management page. Switch it off instead of deleting its record.",
    })


# save which extras customers may choose with this kit
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def package_addons(request, pk):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    package = get_object_or_404(Package, pk=pk, shop=shop)
    form = PackageAddOnsForm(request.POST if request.method == "POST" else None, package=package)
    if request.method == "POST" and form.is_valid():
        # Validate all selections before replacing links; keep the change together.
        with transaction.atomic():
            selected = form.cleaned_data["addons"]
            package.addon_links.exclude(addon__in=selected).delete()
            for addon in selected:
                PackageAddOn.objects.get_or_create(package=package, addon=addon)
        return redirect("inventory:package_manage", pk=package.pk)
    return render(request, "inventory/edit.html", {
        "shop": shop, "form": form, "title": "Choose allowed add-ons",
        "back_url": reverse("inventory:package_manage", args=[pk]),
        "explanation": "Choose same-shop extras for this kit. Inactive extras remain linked but are hidden from new customer quotes.",
    })


# list this shop's bookings using the selected filters
@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def partner_bookings(request):
    from storefront.models import Booking
    from .forms import PartnerBookingFilterForm
    from .preparation import packing_details, partner_attention

    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    form = PartnerBookingFilterForm(request.GET or None)
    bookings = Booking.objects.filter(shop=shop, confirmation_key__isnull=False).select_related("customer").order_by("start_date", "pk")
    if form.is_bound:
        if form.is_valid():
            data = form.cleaned_data
            date_field = "end_date" if data.get("date_kind") == "return" else "start_date"
            if data.get("start"):
                bookings = bookings.filter(**{date_field + "__gte": data["start"]})
            if data.get("end"):
                bookings = bookings.filter(**{date_field + "__lte": data["end"]})
            if data.get("status"):
                bookings = bookings.filter(status=data["status"])
        else:
            bookings = bookings.none()
    rows = []
    for booking in bookings:
        details = packing_details(booking)
        flags = partner_attention(booking, details)
        if form.is_bound and form.is_valid() and form.cleaned_data.get("attention"):
            if not flags[form.cleaned_data["attention"]]:
                continue
        rows.append({"booking": booking, "issues": flags["reasons"], "flags": flags})
    return render(request, "inventory/booking_list.html", {"shop": shop, "form": form, "rows": rows})


# show the accepted contents and exact units for one booking
@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def partner_packing(request, reference):
    from storefront.models import Booking
    from .preparation import packing_details, partner_attention
    from .handover import collection_options
    from .forms import CollectionForm

    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    booking = get_object_or_404(Booking, shop=shop, reference=reference, confirmation_key__isnull=False)
    details = packing_details(booking)
    flags = partner_attention(booking, details)
    return render(request, "inventory/booking_packing.html", {
        "shop": shop, "booking": booking, **details, "issues": flags["reasons"], "flags": flags,
        "collection": collection_options(booking), "collection_form": CollectionForm(),
        "return_record": getattr(booking, "return_record", None),
        "completion_form": CompletionForm(),
        "events": booking.events.select_related("performed_by").all(),
    })


# display this unit's history and validate an explicit condition action
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def unit_maintenance(request, pk):
    from uuid import uuid4
    from .forms import UnitConditionForm
    from .maintenance import change_condition, owned_unit, unit_bookings

    unit = owned_unit(request.user, pk)
    form = UnitConditionForm(request.POST if request.method == "POST" else None,
        initial={"expected_state": unit.state, "request_key": uuid4(),
            "action": "Repair" if unit.state == "Maintenance" else "Maintenance"})
    if request.method == "POST" and form.is_valid():
        try:
            change_condition(request.user, pk, **form.cleaned_data)
        except ValidationError as error:
            form.add_error(None, error)
        else:
            return redirect("inventory:unit_maintenance", pk=pk)
    return render(request, "inventory/maintenance.html", {
        "shop": unit.shop, "unit": unit, "form": form,
        "allocations": unit_bookings(unit),
        "events": unit.condition_events.select_related("performed_by").all(),
        "inspections": unit.allocations.filter(inspection__condition="Damaged").select_related("booking", "inspection"),
    }, status=400 if request.method == "POST" else 200)


# accept a handover only through a protected post
@login_required(login_url="inventory:login")
@require_http_methods(["POST"])
def partner_collect(request, reference):
    from storefront.booking_service import BookingError
    from .forms import CollectionForm
    from .handover import collect_booking, owned_booking
    booking = owned_booking(request.user, reference)
    form = CollectionForm(request.POST)
    if form.is_valid():
        try:
            collect_booking(request.user, reference, confirmed=form.cleaned_data["confirm_handover"])
        except BookingError as error:
            form.add_error(None, str(error))
        else:
            return redirect("inventory:partner_packing", reference=reference)
    return render(request, "inventory/handover.html", {"shop": booking.shop, "booking": booking,
        "form": form, "title": "Record collection", "button_label": "Record collection"}, status=400)


# show the whole-kit inspection form and save all results together
@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def partner_return(request, reference):
    from storefront.booking_service import BookingError
    from .forms import KitReturnForm
    from .handover import owned_booking, return_kit
    booking = owned_booking(request.user, reference)
    record = getattr(booking, "return_record", None)
    if request.method == "GET" and record:
        return redirect("inventory:partner_packing", reference=reference)
    form = KitReturnForm(request.POST if request.method == "POST" else None, booking=booking)
    if booking.status != "Collected" and not record:
        form = KitReturnForm({}, booking=booking)
        form.add_error(None, "Only a collected rental can be returned.")
        return render(request, "inventory/handover.html", {"shop": booking.shop, "booking": booking,
            "form": form, "title": "Return entire kit", "button_label": "Record whole-kit return"}, status=400)
    if request.method == "POST" and form.is_valid():
        try:
            return_kit(request.user, reference, form.inspection_data(), confirmed=form.cleaned_data["confirm_return"])
        except BookingError as error:
            form.add_error(None, str(error))
        else:
            return redirect("inventory:partner_packing", reference=reference)
    return render(request, "inventory/handover.html", {"shop": booking.shop, "booking": booking,
        "form": form, "title": "Return entire kit", "button_label": "Record whole-kit return"},
        status=400 if request.method == "POST" else 200)


@login_required(login_url="inventory:login")
@require_http_methods(["POST"])
def partner_complete(request, reference):
    # reuse the completion service so this page cannot create a second earning
    from storefront.forms import CompletionForm
    from storefront.completion import complete_rental
    from .handover import owned_booking
    from storefront.booking_service import BookingError
    booking = owned_booking(request.user, reference)
    form = CompletionForm(request.POST)
    if form.is_valid():
        try:
            complete_rental(request.user, reference, confirmed=form.cleaned_data["confirm_completion"])
        except BookingError as error:
            form.add_error(None, str(error))
        else:
            return redirect("inventory:partner_packing", reference=reference)
    return render(request, "inventory/handover.html", {"form": form, "booking": booking, "shop": booking.shop, "title": "Complete rental", "button_label": "Complete rental"}, status=400)


@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def partner_earnings(request):
    # keep completed earnings scoped to the signed-in shop owner
    from django.core.exceptions import PermissionDenied
    from storefront.models import Earning
    shop = _owner_shop(request)
    if not shop:
        raise PermissionDenied("A shop owner account is required.")
    earnings = Earning.objects.filter(booking__shop=shop).select_related("booking")
    return render(request, "inventory/earnings.html", {"shop": shop, "earnings": earnings})
