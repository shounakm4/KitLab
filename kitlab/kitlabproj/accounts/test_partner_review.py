# check partner review with fictional records and isolated test data
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError
from django.test import TestCase
from django.urls import reverse

from inventory.models import ApprovalDecision, Shop
from inventory.partner_review import record_decision, submit_application
from .access import PARTNER_APPLICANTS, PLATFORM_EMPLOYEES


# group the checks for partner review tests
class PartnerReviewTests(TestCase):
    # prepare fictional records so each check starts from a known situation
    @classmethod
    def setUpTestData(cls):
        # keep separate accounts for each role so permission checks use different users
        User = get_user_model()
        cls.applicant = User.objects.create_user(username="applicant")
        cls.other = User.objects.create_user(username="other-partner")
        cls.customer = User.objects.create_user(username="customer")
        cls.employee = User.objects.create_user(username="reviewer")
        cls.second_employee = User.objects.create_user(username="second-reviewer")
        applicants = Group.objects.create(name=PARTNER_APPLICANTS)
        employees = Group.objects.create(name=PLATFORM_EMPLOYEES)
        cls.applicant.groups.add(applicants)
        cls.other.groups.add(applicants)
        cls.employee.groups.add(employees)
        cls.second_employee.groups.add(employees)

    # prepare fictional records so each check starts from a known situation
    def setUp(self):
        # start each test with a known session or clock so results are repeatable
        self.client.force_login(self.applicant)

    # build fictional business details with any changes needed by the test
    def details(self, **changes):
        # builds sample business details with any overrides needed by the test
        details = {
            "name": "Local Events",
            "contact": "Business contact",
            "description": "Rental business",
            "collection_address": "10 Example Road",
            "collection_area": "Queenstown",
        }
        details.update(changes)
        return details

    # save the fictional partner application used by this check
    def create_application(self):
        # create the sample application through the service instead of bypassing its rules
        return submit_application(self.applicant, self.details())

    # build the employee review address for this shop
    def decision_url(self, shop):
        # builds the employee review url for the given shop
        return reverse("partner_review_detail", args=[shop.pk])

    # check: complete rejection resubmission approval journey
    def test_complete_rejection_resubmission_approval_journey(self):
        # covers rejection, corrected details and final approval with both decisions retained
        response = self.client.post(reverse("accounts:application_edit"), self.details())
        self.assertRedirects(response, reverse("accounts:application_status"))
        shop = Shop.objects.get(owner=self.applicant)
        self.assertEqual((shop.approval_status, shop.review_revision), ("Pending", 1))
        self.client.force_login(self.employee)
        self.assertRedirects(self.client.post(self.decision_url(shop), {
            "outcome": "Rejected", "reason": "Please clarify collection details", "revision": 1,
        }), self.decision_url(shop))
        first = shop.approval_decisions.get()
        self.assertEqual(first.employee, self.employee)
        self.assertIsNotNone(first.created_at)
        self.assertEqual(first.details["collection_address"], "10 Example Road")
        self.client.force_login(self.applicant)
        self.assertContains(self.client.get(reverse("accounts:application_status")), "Please clarify")
        self.assertRedirects(self.client.post(reverse("accounts:application_edit"), self.details(
            collection_address="20 Corrected Road", revision=2,
        )), reverse("accounts:application_status"))
        shop.refresh_from_db()
        self.assertEqual((shop.approval_status, shop.review_revision), ("Pending", 3))
        self.client.force_login(self.employee)
        self.assertRedirects(self.client.post(self.decision_url(shop), {
            "outcome": "Approved", "reason": "Collection details checked", "revision": 3,
        }), self.decision_url(shop))
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Approved")
        self.assertEqual(shop.approval_decisions.count(), 2)
        first.refresh_from_db()
        self.assertEqual(first.details["collection_address"], "10 Example Road")
        self.assertEqual(shop.approval_decisions.first().details["collection_address"], "20 Corrected Road")

    # check: application uses authenticated owner and pending status
    def test_application_uses_authenticated_owner_and_pending_status(self):
        # checks that posted owner and approval values cannot change application authority
        self.client.post(reverse("accounts:application_edit"), self.details(
            owner=self.other.pk, approval_status="Approved", shop=999, review_revision=999,
        ))
        shop = Shop.objects.get()
        self.assertEqual(shop.owner, self.applicant)
        self.assertEqual((shop.approval_status, shop.review_revision), ("Pending", 1))
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: incomplete application creates no shop
    def test_incomplete_application_creates_no_shop(self):
        # checks that missing business details prevent the shop from being saved
        response = self.client.post(reverse("accounts:application_edit"), self.details(contact=" "))
        self.assertIn("contact", response.context["form"].errors)
        self.assertFalse(Shop.objects.exists())

    # check: repeat application and pending edit do not duplicate or overwrite
    def test_repeat_application_and_pending_edit_do_not_duplicate_or_overwrite(self):
        # checks that resubmitting a pending application leaves the original unchanged
        shop = self.create_application()
        response = self.client.post(reverse("accounts:application_edit"), self.details(name="Overwritten"))
        self.assertRedirects(response, reverse("accounts:application_status"))
        shop.refresh_from_db()
        self.assertEqual(Shop.objects.count(), 1)
        self.assertEqual(shop.name, "Local Events")

    # check: customer and anonymous cannot apply or review
    def test_customer_and_anonymous_cannot_apply_or_review(self):
        # checks that customers and signed-out visitors cannot use the partner review pages
        shop = self.create_application()
        urls = [reverse("accounts:application_status"), reverse("accounts:application_edit"),
                reverse("partner_review_list"), self.decision_url(shop)]
        self.client.force_login(self.customer)
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 403)
            expected = 405 if url in [reverse("accounts:application_status"), reverse("partner_review_list")] else 403
            self.assertEqual(self.client.post(url, self.details()).status_code, expected)
        self.client.logout()
        for url in urls:
            self.assertEqual(self.client.get(url).status_code, 302)

    # check: other partner sees and changes only their own application
    def test_other_partner_sees_and_changes_only_their_own_application(self):
        # checks that another owner cannot read or overwrite this application
        shop = self.create_application()
        self.client.force_login(self.other)
        response = self.client.get(reverse("accounts:application_status"), {"shop": shop.pk})
        self.assertNotContains(response, "10 Example Road")
        self.client.post(reverse("accounts:application_edit"), self.details(
            name="Other business", shop=shop.pk, owner=self.applicant.pk,
        ))
        shop.refresh_from_db()
        self.assertEqual(shop.name, "Local Events")
        self.assertEqual(Shop.objects.get(owner=self.other).name, "Other business")
        self.assertEqual(self.client.get(self.decision_url(shop)).status_code, 403)

    # check: no self approval even for employee owner
    def test_no_self_approval_even_for_employee_owner(self):
        # checks that employee membership does not allow approval of an owned shop
        shop = self.create_application()
        self.applicant.groups.add(Group.objects.get(name=PLATFORM_EMPLOYEES))
        response = self.client.post(self.decision_url(shop), {
            "outcome": "Approved", "reason": "Self approval", "revision": 1,
        })
        self.assertEqual(response.status_code, 403)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Pending")
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: reason and outcome required and no state change on invalid form
    def test_reason_and_outcome_required_and_no_state_change_on_invalid_form(self):
        # checks that invalid review input leaves the application pending
        shop = self.create_application()
        self.client.force_login(self.employee)
        for change in [{"reason": " "}, {"outcome": "Suspended"}, {"revision": "bad"}, {"reason": "x" * 1001}]:
            response = self.client.post(self.decision_url(shop), {
                "outcome": "Approved", "reason": "Checked", "revision": 1, **change,
            })
            self.assertTrue(response.context["form"].errors)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Pending")
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: duplicate or second employee decision has no extra effect
    def test_duplicate_or_second_employee_decision_has_no_extra_effect(self):
        # checks that opening the page or repeating a decision adds no extra review
        shop = self.create_application()

        # opening a review page must not submit a decision.
        self.client.force_login(self.employee)
        self.client.get(self.decision_url(shop), {
            "outcome": "Approved", "reason": "Not submitted", "revision": 1,
        })
        self.assertFalse(ApprovalDecision.objects.exists())

        record_decision(self.employee, shop.pk, "Approved", "Checked", 1)
        for employee in [self.employee, self.second_employee]:
            with self.assertRaises(ValidationError):
                record_decision(employee, shop.pk, "Rejected", "Old form", 1)
        self.assertEqual(ApprovalDecision.objects.count(), 1)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Approved")

    # check: old employee form rejected after owner changes details
    def test_old_employee_form_rejected_after_owner_changes_details(self):
        # checks that an employee cannot approve details changed since the form was opened
        shop = self.create_application()
        self.client.post(reverse("inventory:shop_edit"), self.details(collection_address="Changed road"))
        with self.assertRaises(ValidationError):
            record_decision(self.employee, shop.pk, "Approved", "Saw old road", 1)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Pending")
        self.assertEqual(shop.review_revision, 2)
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: old review from before rejection cannot approve resubmission
    def test_old_review_from_before_rejection_cannot_approve_resubmission(self):
        # checks that a review from the previous application version is rejected
        shop = self.create_application()
        record_decision(self.employee, shop.pk, "Rejected", "Correct details", 1)
        submit_application(self.applicant, self.details(), revision=2)
        with self.assertRaises(ValidationError):
            record_decision(self.second_employee, shop.pk, "Approved", "Old pending form", 1)
        self.assertEqual(ApprovalDecision.objects.count(), 1)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Pending")

    # check: stale resubmission does not change rejected details
    def test_stale_resubmission_does_not_change_rejected_details(self):
        # checks that an old resubmission form cannot overwrite the current details
        shop = self.create_application()
        record_decision(self.employee, shop.pk, "Rejected", "Correct details", 1)
        response = self.client.post(reverse("accounts:application_edit"), self.details(name="Not saved", revision=1))
        self.assertTrue(response.context["form"].non_field_errors())
        shop.refresh_from_db()
        self.assertEqual((shop.name, shop.approval_status), ("Local Events", "Rejected"))

    # check: history save failure rolls back decision state
    def test_history_save_failure_rolls_back_decision_state(self):
        # checks that a failed history save also undoes the approval change
        shop = self.create_application()
        with patch("inventory.partner_review.ApprovalDecision.objects.create", side_effect=IntegrityError("failed")):
            with self.assertRaises(IntegrityError):
                record_decision(self.employee, shop.pk, "Approved", "Checked", 1)
        shop.refresh_from_db()
        self.assertEqual((shop.approval_status, shop.review_revision), ("Pending", 1))
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: review filters and invalid filter are safe
    def test_review_filters_and_invalid_filter_are_safe(self):
        # checks application filters, invalid choices and a missing shop
        shop = self.create_application()
        self.client.force_login(self.employee)
        self.assertContains(self.client.get(reverse("partner_review_list")), "Local Events")
        self.assertNotContains(self.client.get(reverse("partner_review_list"), {"status": "Rejected"}), "Local Events")
        self.assertContains(self.client.get(reverse("partner_review_list"), {"shop": "local"}), "Local Events")
        response = self.client.get(reverse("partner_review_list"), {"status": "Invalid"})
        self.assertTrue(response.context["form"].errors)
        self.assertNotContains(response, "Local Events")
        self.assertEqual(self.client.get(reverse("partner_review_detail", args=[shop.pk + 99])).status_code, 404)

    # check: service checks permissions independently of views
    def test_service_checks_permissions_independently_of_views(self):
        # checks permissions when the service is called without a view
        shop = self.create_application()
        with self.assertRaises(PermissionDenied):
            submit_application(self.customer, self.details())
        with self.assertRaises(PermissionDenied):
            record_decision(self.applicant, shop.pk, "Approved", "Forged", 1)

    # check: revoked employee membership cannot post review
    def test_revoked_employee_membership_cannot_post_review(self):
        # checks that removing the employee role immediately blocks new decisions
        shop = self.create_application()
        self.client.force_login(self.employee)
        self.employee.groups.clear()
        response = self.client.post(self.decision_url(shop), {
            "outcome": "Approved", "reason": "Checked", "revision": 1,
        })
        self.assertEqual(response.status_code, 403)
        shop.refresh_from_db()
        self.assertEqual(shop.approval_status, "Pending")
        self.assertFalse(ApprovalDecision.objects.exists())

    # check: review revision has one decision at database level
    def test_review_revision_has_one_decision_at_database_level(self):
        # checks that the database rejects a second decision for the same version
        from django.db import transaction
        shop = self.create_application()
        record_decision(self.employee, shop.pk, "Rejected", "Correct details", 1)
        with self.assertRaises(IntegrityError), transaction.atomic():
            ApprovalDecision.objects.create(
                shop=shop, employee=self.second_employee, outcome="Approved", reason="Duplicate",
                reviewed_revision=1, details=self.details(),
            )
        self.assertEqual(ApprovalDecision.objects.count(), 1)

    # check: resubmission rejects missing or malformed revision
    def test_resubmission_rejects_missing_or_malformed_revision(self):
        # checks that a missing or invalid version cannot overwrite rejected details
        shop = self.create_application()
        record_decision(self.employee, shop.pk, "Rejected", "Correct details", 1)
        for revision in ["", "not-a-number", "-1", "0"]:
            response = self.client.post(reverse("accounts:application_edit"), self.details(
                name="Must not overwrite", revision=revision,
            ))
            self.assertTrue(response.context["form"].non_field_errors())
            shop.refresh_from_db()
            self.assertEqual((shop.name, shop.approval_status, shop.review_revision),
                             ("Local Events", "Rejected", 2))

    # check: review decision controls real package publication
    def test_review_decision_controls_real_package_publication(self):
        # checks that only an approved shop can publish its package
        from inventory.models import EquipmentType, Package, PackageComponent
        shop = self.create_application()
        equipment_type = EquipmentType.objects.create(shop=shop, name="Projector")
        package = Package.objects.create(shop=shop, title="Application gate kit", category="Meeting",
                                         description="Review integration", price="10.00")
        PackageComponent.objects.create(package=package, equipment_type=equipment_type, quantity=1)
        publication_url = reverse("inventory:package_publication", args=[package.pk])
        for status in ["Pending", "Rejected"]:
            if status == "Rejected":
                record_decision(self.employee, shop.pk, "Rejected", "Clarify details", 1)
            self.client.post(publication_url, {"action": "publish"})
            package.refresh_from_db()
            self.assertFalse(package.is_published)
            self.assertEqual(self.client.get(reverse("package_detail", args=[package.pk])).status_code, 404)
        submit_application(self.applicant, self.details(), revision=2)
        record_decision(self.employee, shop.pk, "Approved", "Checked details", 3)
        self.assertEqual(self.client.post(publication_url, {"action": "publish"}).status_code, 302)
        package.refresh_from_db()
        self.assertTrue(package.is_published)
        self.assertEqual(self.client.get(reverse("package_detail", args=[package.pk])).status_code, 200)
