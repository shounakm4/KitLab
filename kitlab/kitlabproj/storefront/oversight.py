# compare accepted charges with payment history and flag bookings that need attention
from datetime import datetime, time
from decimal import Decimal
from zoneinfo import ZoneInfo

from django.conf import settings
from django.utils import timezone


ZERO = Decimal("0.00")


# compare accepted item totals, extension charges, payments and refunds
def booking_money(booking):
    payments = list(booking.payments.all())
    refunds = []
    paid = ZERO
    refunded = ZERO
    for payment in payments:
        paid += payment.amount
        # the payment may not have a related refund yet.
        refund = getattr(payment, "refund", None)
        if refund is not None:
            refunds.append(refund)
            refunded += refund.amount

    issues = []
    # older stock-only records have no accepted checkout or payment to reconcile.
    if booking.confirmation_key is not None:
        accepted_daily = ZERO
        for line in booking.lines.all():
            accepted_daily += line.daily_price
        expected_total = accepted_daily * booking.rental_days
        if accepted_daily != booking.daily_charge or booking.total != expected_total:
            issues.append("Accepted item prices do not reconcile with the booking total.")

        # keep the original payment separate from charges for accepted extra days
        initial = [payment for payment in payments if payment.kind == "Initial"]
        original_total = booking.initial_total if booking.initial_total is not None else booking.total
        original_end = booking.initial_end_date or booking.end_date
        if len(initial) != 1 or initial[0].amount != original_total:
            issues.append("Original payment does not match the accepted booking.")
        if any(payment.request_key != booking.confirmation_key for payment in initial):
            issues.append("Payment request key does not match the booking.")
        if original_total != accepted_daily * ((original_end - booking.start_date).days + 1):
            issues.append("Original rental period does not match its accepted charge.")

        extensions = list(booking.extensions.all())
        extra_payments = {payment.extension_id: payment for payment in payments if payment.kind == "Extension"}
        expected_end = original_end
        extension_problem = len(extra_payments) != len(extensions)
        for extension in extensions:
            payment = extra_payments.get(extension.pk)
            # check the extension payment, continuous dates and preserved accepted rates separately
            payment_matches = (payment is not None and payment.amount == extension.charge
                               and payment.request_key == extension.request_key)
            dates_match = (extension.previous_end_date == expected_end
                           and extension.new_end_date > extension.previous_end_date
                           and extension.extra_days == (extension.new_end_date - extension.previous_end_date).days)
            rates_match = (extension.daily_charge == booking.daily_charge
                           and extension.commission_rate == booking.commission_rate
                           and extension.charge == extension.daily_charge * extension.extra_days)
            if not payment_matches or not dates_match or not rates_match:
                extension_problem = True
            expected_end = extension.new_end_date
        if expected_end != booking.end_date or extension_problem:
            issues.append("Extension dates, payments or original rates do not reconcile.")
        if paid != booking.total or any(payment.kind not in ("Initial", "Extension") for payment in payments):
            issues.append("Payments do not match the current accepted rental total.")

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


# calculate overdue, uncollected and inconsistent-record warnings without changing state
def booking_attention(booking, money, now=None):
    if now is None:
        now = timezone.now()
    singapore = ZoneInfo(settings.TIME_ZONE)
    pickup = timezone.make_aware(datetime.combine(booking.start_date, time(9)), singapore)
    due = timezone.make_aware(datetime.combine(booking.end_date, time(18)), singapore)
    overdue = (booking.status == "Collected" and getattr(booking, "return_record", None) is None and now > due)
    uncollected = booking.status == "Confirmed" and now >= pickup
    reasons = list(money["issues"])
    returned = getattr(booking, "return_record", None) is not None
    if returned and booking.status == "Collected":
        # show the remaining business task without claiming the equipment is still out
        reasons.append("Whole kit returned; completion and earnings are pending.")
    if booking.status in ("Confirmed", "Collected") and not returned:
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


# attach money checks and attention flags to each matching booking
def oversight_rows(bookings, attention=""):
    rows = []
    for booking in bookings:
        money = booking_money(booking)
        flags = booking_attention(booking, money)
        if attention and not flags[attention]:
            continue
        rows.append({"booking": booking, "money": money, "flags": flags})
    return rows


# add matching payments and refunds and count records with money issues
def financial_summary(rows):
    # add each booking once so the page totals do not count a payment twice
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
