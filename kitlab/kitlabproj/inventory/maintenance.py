"""Owner-scoped maintenance actions preserve bookings and their exact allocations."""
from uuid import UUID

from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, OperationalError, transaction
from django.shortcuts import get_object_or_404

from .handover import _check_transaction
from .models import EquipmentUnit, UnitConditionEvent


# authorize both page reads and the fresh lookup inside each write transaction
def owned_unit(user, unit_id):
    if not user.is_authenticated or not user.is_active:
        raise PermissionDenied("An active shop owner is required.")
    return get_object_or_404(EquipmentUnit.objects.select_related("shop", "equipment_type"),
        pk=unit_id, shop__owner=user)


# show unresolved customer bookings without changing or replacing their units
def unit_bookings(unit):
    return unit.allocations.filter(booking__confirmation_key__isnull=False,
        booking__status__in=["Confirmed", "Collected"], booking__return_record__isnull=True
    ).select_related("booking").order_by("start_date", "pk")


# save condition and its explanation together, or leave both unchanged
def change_condition(user, unit_id, action, reason, expected_state, request_key):
    try:
        request_key = UUID(str(request_key))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Reload the unit before submitting this action.")
    reason = reason.strip() if isinstance(reason, str) else ""
    if not reason or len(reason) > 1000:
        raise ValidationError("Provide a reason of at most 1000 characters.")
    transitions = {("Active", "Maintenance"): "Maintenance", ("Active", "Retire"): "Retired",
        ("Maintenance", "Retire"): "Retired", ("Maintenance", "Repair"): "Active"}
    try:
        with transaction.atomic():
            _check_transaction()
            unit = owned_unit(user, unit_id)
            existing = UnitConditionEvent.objects.filter(request_key=request_key).first()
            if existing:
                # a retried action returns its original record, even after a later repair
                if (existing.unit_id, existing.performed_by_id, existing.action,
                        existing.reason, existing.previous_state) != (unit.pk, user.pk, action, reason, expected_state):
                    raise PermissionDenied("This action key belongs to a different request.")
                return existing
            target = transitions.get((unit.state, action))
            if unit.state != expected_state or target is None:
                raise ValidationError("The condition changed or this action is not allowed. Reload the unit.")
            # a repair cannot claim that equipment still with a customer is available
            if action == "Repair" and unit.allocations.filter(booking__status="Collected",
                    booking__return_record__isnull=True).exists():
                raise ValidationError("Record the whole-kit return before completing this unit's repair.")
            event = UnitConditionEvent.objects.create(unit=unit, performed_by=user, action=action,
                previous_state=unit.state, new_state=target, reason=reason, request_key=request_key)
            unit.state = target
            unit.save(update_fields=["state"])
            # allocations, booking states, accepted prices and money stay untouched
            return event
    except OperationalError as error:
        if "locked" in str(error).lower() or "busy" in str(error).lower():
            raise ValidationError("Maintenance is busy. Retry; the action will not be recorded twice.") from error
        raise
    except IntegrityError as error:
        raise ValidationError("The condition change could not be saved. Reload and retry.") from error
