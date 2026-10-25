from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_http_methods

from .forms import EquipmentTypeForm, EquipmentUnitForm, ShopForm
from .models import EquipmentType, EquipmentUnit, Shop


def _owner_shop(request):
    # A trusted shop-owner relationship grants access, not a posted role or shop ID.
    return Shop.objects.filter(owner=request.user).first()


def _no_shop(request):
    return render(request, "inventory/no_shop.html", status=403)


@login_required(login_url="inventory:login")
@require_http_methods(["GET"])
def dashboard(request):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    return render(request, "inventory/dashboard.html", {
        "shop": shop,
        "equipment_types": shop.equipment_types.all(),
        "units": shop.units.select_related("equipment_type").all(),
    })


@login_required(login_url="inventory:login")
@require_http_methods(["GET", "POST"])
def shop_edit(request):
    shop = _owner_shop(request)
    if shop is None:
        return _no_shop(request)
    form = ShopForm(request.POST if request.method == "POST" else None, instance=shop)
    if request.method == "POST" and form.is_valid():
        form.save()
        return redirect("inventory:dashboard")
    return render(request, "inventory/edit.html", {
        "form": form, "title": "Edit shop", "shop": shop,
        "explanation": "Update your shop and collection details. Approval is managed by the platform team.",
    })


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
                form.save()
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
        "explanation": "Each unit is one physical item. Keep its history by changing state instead of deleting it. Its equipment type is fixed after creation.",
    })
