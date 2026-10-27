from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


ZERO = Decimal("0.00")


def booking_money(booking):
    payments = list(booking.payments.all())
    refunds = []
    paid = ZERO
    refunded = ZERO
    for payment in payments:
        paid += payment.amount
        # The payment may not have a related refund yet.
        refund = getattr(payment, "refund", None)
        if refund is not None:
            refunds.append(refund)
            refunded += refund.amount

    issues = []
    # Older stock-only records have no accepted checkout or payment to reconcile.
    if booking.confirmation_key is not None:
        accepted_daily = ZERO
        for line in booking.lines.all():
            accepted_daily += line.daily_price
        expected_total = accepted_daily * booking.rental_days
        if accepted_daily != booking.daily_charge or booking.total != expected_total:
            issues.append("Accepted item prices do not reconcile with the booking total.")

        # There should be exactly one initial payment at this project stage.
        if len(payments) != 1:
            issues.append("Original payment does not match the accepted booking.")
        elif payments[0].kind != "Initial" or paid != booking.total:
            issues.append("Original payment does not match the accepted booking.")

        for payment in payments:
            if payment.request_key != booking.confirmation_key:
                issues.append("Payment request key does not match the booking.")
                break  # Report each type of issue once.
        for refund in refunds:
            if refund.amount != refund.payment.amount:
                issues.append("Refund does not match its original payment.")
                break

        if booking.status == "Cancelled" and (len(refunds) != 1 or refunded != booking.total):
            issues.append("Cancelled purchase does not have one matching full refund.")
        if booking.status != "Cancelled" and refunds:
            issues.append("A refund is attached to an uncancelled purchase.")
    return {
        "payments": payments,
        "refunds": refunds,
        "paid": paid,
        "refunded": refunded,
        "net": paid - refunded,
        "issues": issues,
    }


def booking_attention(booking, money, now=None):
    if now is None:
        now = timezone.now()
    singapore = ZoneInfo(settings.TIME_ZONE)
    pickup = timezone.make_aware(datetime.combine(booking.start_date, time(9)), singapore)
    due = timezone.make_aware(datetime.combine(booking.end_date, time(18)), singapore)
    overdue = booking.status == "Collected" and now > due
    uncollected = booking.status == "Confirmed" and now >= pickup
    reasons = list(money["issues"])
    if booking.status in ("Confirmed", "Collected"):
        for allocation in booking.allocations.all():
            if allocation.unit.state != "Active":
                reasons.append("An allocated unit is in maintenance or retired.")
                break
    if overdue:
        reasons.append("Collected rental is overdue for return.")
    if uncollected:
        reasons.append("Confirmed rental has not been collected after pickup time.")
    return {
        "overdue": overdue,
        "uncollected": uncollected,
        "needs_attention": bool(reasons),
        "reasons": reasons,
    }


def oversight_rows(bookings, attention=""):
    rows = []
    for booking in bookings:
        money = booking_money(booking)
        flags = booking_attention(booking, money)
        if attention and not flags[attention]:
            continue
        rows.append({"booking": booking, "money": money, "flags": flags})
    return rows


def financial_summary(rows):
    paid = ZERO
    refunded = ZERO
    needs_attention = 0
    for row in rows:
        money = row["money"]
        paid += money["paid"]
        refunded += money["refunded"]
        if money["issues"]:
            needs_attention += 1

    return {
        "paid": paid,
        "refunded": refunded,
        "net": paid - refunded,
        "needs_attention": needs_attention,
    }
