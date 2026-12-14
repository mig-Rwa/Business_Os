import unittest
from dataclasses import replace

from core.access import (
    AccessDenied,
    Membership,
    Permission,
    Principal,
    Role,
    authorize,
    resolve_tenant_context,
)


class TenantAccessPolicyTests(unittest.TestCase):
    def setUp(self):
        self.memberships = {
            ('owner-1', 'tenant-a'): Membership(
                id='membership-owner-a',
                user_id='owner-1',
                tenant_id='tenant-a',
                role=Role.OWNER,
                is_active=True,
            ),
            ('manager-1', 'tenant-a'): Membership(
                id='membership-manager-a',
                user_id='manager-1',
                tenant_id='tenant-a',
                role=Role.MANAGER,
                is_active=True,
            ),
            ('staff-1', 'tenant-a'): Membership(
                id='membership-staff-a',
                user_id='staff-1',
                tenant_id='tenant-a',
                role=Role.STAFF,
                is_active=True,
            ),
        }

        self.owner = Principal('owner-1')
        self.manager = Principal('manager-1')
        self.staff = Principal('staff-1')

        def lookup(user_id, tenant_id):
            return self.memberships.get((user_id, tenant_id))

        self.lookup = lookup

    def test_context_is_resolved_from_authenticated_membership(self):
        context = resolve_tenant_context(self.manager, 'tenant-a', self.lookup)

        self.assertEqual(context.user_id, 'manager-1')
        self.assertEqual(context.tenant_id, 'tenant-a')
        self.assertEqual(context.membership_id, 'membership-manager-a')

    def test_unauthenticated_principal_cannot_resolve_tenant(self):
        anonymous = Principal('')
        with self.assertRaises(AccessDenied):
            resolve_tenant_context(anonymous, 'tenant-a', self.lookup)

    def test_unrelated_tenant_selection_is_denied_without_leaking_membership(self):
        with self.assertRaises(AccessDenied) as raised:
            resolve_tenant_context(self.manager, 'tenant-b', self.lookup)

        self.assertEqual(str(raised.exception), 'Access denied')

    def test_forged_context_cannot_authorize_a_different_authenticated_principal(self):
        owner_context = resolve_tenant_context(self.owner, 'tenant-a', self.lookup)

        with self.assertRaises(AccessDenied):
            authorize(self.manager, owner_context, Permission.MODULE_ACTIVATE, self.lookup)

    def test_revocation_after_context_creation_is_rechecked(self):
        context = resolve_tenant_context(self.manager, 'tenant-a', self.lookup)
        self.memberships[('manager-1', 'tenant-a')] = replace(
            self.memberships[('manager-1', 'tenant-a')], is_active=False
        )

        with self.assertRaises(AccessDenied):
            authorize(self.manager, context, Permission.EQUIPMENT_READ, self.lookup)

    def test_manager_can_operate_equipment_but_cannot_activate_modules(self):
        context = resolve_tenant_context(self.manager, 'tenant-a', self.lookup)

        authorize(self.manager, context, Permission.EQUIPMENT_WRITE, self.lookup)
        with self.assertRaises(AccessDenied):
            authorize(self.manager, context, Permission.MODULE_ACTIVATE, self.lookup)

    def test_staff_is_denied_by_default(self):
        context = resolve_tenant_context(self.staff, 'tenant-a', self.lookup)

        with self.assertRaises(AccessDenied):
            authorize(self.staff, context, Permission.CUSTOMER_READ, self.lookup)

    def test_owner_can_activate_modules_and_read_audit(self):
        context = resolve_tenant_context(self.owner, 'tenant-a', self.lookup)

        authorize(self.owner, context, Permission.MODULE_ACTIVATE, self.lookup)
        authorize(self.owner, context, Permission.AUDIT_READ, self.lookup)


if __name__ == '__main__':
    unittest.main()
