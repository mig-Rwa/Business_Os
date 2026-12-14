import uuid

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase

from core.access import AccessDenied, Permission, Principal
from core.models import AuditEvent, Membership, Tenant
from core.services import (
    record_audit_event,
    require_permission,
    resolve_user_tenant_context,
)


class TenantFoundationTests(TestCase):
    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            username='owner-a', password='test-password'
        )
        self.manager = get_user_model().objects.create_user(
            username='manager-a', password='test-password'
        )
        self.staff = get_user_model().objects.create_user(
            username='staff-a', password='test-password'
        )
        self.tenant = Tenant.objects.create(name='Tenant A')
        self.owner_membership = Membership.objects.create(
            tenant=self.tenant, user=self.owner, role=Membership.Role.OWNER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.manager, role=Membership.Role.MANAGER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.staff, role=Membership.Role.STAFF
        )
        self.owner_principal = Principal(pk=str(self.owner.pk))
        self.manager_principal = Principal(pk=str(self.manager.pk))
        self.staff_principal = Principal(pk=str(self.staff.pk))

    def test_membership_is_unique_per_tenant_but_user_can_join_another_tenant(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            Membership.objects.create(
                tenant=self.tenant, user=self.owner, role=Membership.Role.STAFF
            )

        other_tenant = Tenant.objects.create(name='Tenant B')
        other_membership = Membership.objects.create(
            tenant=other_tenant, user=self.owner, role=Membership.Role.OWNER
        )
        self.assertEqual(other_membership.user_id, self.owner.id)
        self.assertNotEqual(other_membership.tenant_id, self.tenant.id)

    def test_nonmember_cannot_resolve_selected_tenant(self):
        other_tenant = Tenant.objects.create(name='Tenant B')

        with self.assertRaises(AccessDenied):
            resolve_user_tenant_context(self.manager, other_tenant.id)

    def test_revoked_membership_is_denied_after_context_was_resolved(self):
        context = resolve_user_tenant_context(self.manager, self.tenant.id)
        membership = Membership.objects.get(user=self.manager, tenant=self.tenant)
        membership.revoke()

        with self.assertRaises(AccessDenied):
            require_permission(self.manager_principal, context, Permission.EQUIPMENT_READ)

    def test_manager_can_operate_equipment_but_cannot_activate_a_module(self):
        context = resolve_user_tenant_context(self.manager, self.tenant.id)

        require_permission(self.manager_principal, context, Permission.EQUIPMENT_WRITE)
        with self.assertRaises(AccessDenied):
            require_permission(self.manager_principal, context, Permission.MODULE_ACTIVATE)

    def test_staff_is_default_denied_without_sensitive_data_in_error(self):
        context = resolve_user_tenant_context(self.staff, self.tenant.id)

        with self.assertRaises(AccessDenied) as raised:
            require_permission(self.staff_principal, context, Permission.CUSTOMER_READ)
        self.assertEqual(str(raised.exception), 'Access denied')

    def test_audit_event_uses_context_and_contains_no_prompt_payload(self):
        context = resolve_user_tenant_context(self.owner, self.tenant.id)
        request_id = uuid.uuid4()

        event = record_audit_event(
            self.owner_principal,
            context,
            request_id=request_id,
            channel=AuditEvent.Channel.WEB,
            operation='module.activate',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
            resource_type='module',
            resource_id='11111111-1111-5111-8111-111111111111',
        )

        self.assertEqual(uuid.UUID(event.membership_id), self.owner_membership.id)
        self.assertEqual(event.membership.user_id, self.owner.id)
        self.assertEqual(event.membership.tenant_id, self.tenant.id)
        self.assertEqual(event.request_id, request_id)
        self.assertFalse(hasattr(event, 'prompt'))
        self.assertFalse(hasattr(event, 'payload'))

    def test_audit_event_cannot_be_updated_or_deleted_through_model_instance(self):
        context = resolve_user_tenant_context(self.owner, self.tenant.id)
        event = record_audit_event(
            self.owner_principal,
            context,
            request_id=uuid.uuid4(),
            channel=AuditEvent.Channel.WEB,
            operation='customer.read',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
        )

        event.operation = 'customer.delete'
        with self.assertRaises(ValidationError):
            event.save()
        with self.assertRaises(ValidationError):
            event.delete()

    def test_audit_queryset_cannot_update_or_delete(self):
        context = resolve_user_tenant_context(self.owner, self.tenant.id)
        event = record_audit_event(
            self.owner_principal,
            context,
            request_id=uuid.uuid4(),
            channel=AuditEvent.Channel.WEB,
            operation='customer.read',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
        )

        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).update(operation='customer.delete')
        with self.assertRaises(ValidationError):
            AuditEvent.objects.filter(pk=event.pk).delete()

    def test_audit_event_rejects_non_opaque_resource_id(self):
        context = resolve_user_tenant_context(self.owner, self.tenant.id)

        with self.assertRaises(ValueError):
            record_audit_event(
                self.owner_principal,
                context,
                request_id=uuid.uuid4(),
                channel=AuditEvent.Channel.WEB,
                operation='module.activate',
                decision=AuditEvent.Decision.ALLOW,
                outcome=AuditEvent.Outcome.SUCCEEDED,
                resource_id='equipment-v1',
            )

    def test_audit_event_is_denied_when_membership_is_revoked_before_write(self):
        context = resolve_user_tenant_context(self.owner, self.tenant.id)
        self.owner_membership.revoke()

        with self.assertRaises(AccessDenied):
            record_audit_event(
                self.owner_principal,
                context,
                request_id=uuid.uuid4(),
                channel=AuditEvent.Channel.WEB,
                operation='module.activate',
                decision=AuditEvent.Decision.ALLOW,
                outcome=AuditEvent.Outcome.SUCCEEDED,
            )

    def test_audit_event_is_denied_when_principal_differs_from_context(self):
        owner_context = resolve_user_tenant_context(self.owner, self.tenant.id)

        with self.assertRaises(AccessDenied):
            record_audit_event(
                self.manager_principal,
                owner_context,
                request_id=uuid.uuid4(),
                channel=AuditEvent.Channel.WEB,
                operation='module.activate',
                decision=AuditEvent.Decision.ALLOW,
                outcome=AuditEvent.Outcome.SUCCEEDED,
            )
