import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.access import Principal
from core.models import Membership, Tenant
from core.modules import create_module_draft
from core.proposals import approve_proposal, create_proposal, execute_proposal
from core.registry import list_available_operations, list_operations
from core.services import resolve_user_tenant_context


MODULE_DEFINITION = {
    'key': 'equipment',
    'label': 'Equipment',
    'schema_version': 1,
    'fields': [
        {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
        {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
        {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
    ],
    'views': {'list': ['name', 'serial', 'status']},
    'access': {
        'read': ['owner', 'manager'],
        'create': ['owner', 'manager'],
        'update': ['owner', 'manager'],
    },
}


class OperationRegistryTests(TestCase):
    def setUp(self):
        self.password = 'test-password-123'
        self.tenant = Tenant.objects.create(name='Tenant A')
        user_model = get_user_model()

        self.owner = user_model.objects.create_user(
            username='owner', password=self.password
        )
        self.manager = user_model.objects.create_user(
            username='manager', password=self.password
        )
        self.staff = user_model.objects.create_user(
            username='staff', password=self.password
        )

        Membership.objects.create(
            tenant=self.tenant,
            user=self.owner,
            role=Membership.Role.OWNER,
        )
        Membership.objects.create(
            tenant=self.tenant,
            user=self.manager,
            role=Membership.Role.MANAGER,
        )
        Membership.objects.create(
            tenant=self.tenant,
            user=self.staff,
            role=Membership.Role.STAFF,
        )

    def context(self, user, tenant=None):
        return resolve_user_tenant_context(user, str((tenant or self.tenant).id))

    def principal(self, user):
        return Principal(pk=str(user.pk))

    def activate_module(self, user, context):
        principal = self.principal(user)
        module = create_module_draft(principal, context, MODULE_DEFINITION)
        proposal = create_proposal(
            principal,
            context,
            operation='module.activate',
            payload={'definition_id': str(module.id)},
            target_type='module',
            target_id=str(module.id),
        )
        approve_proposal(principal, context, str(proposal.id))
        execute_proposal(
            principal,
            context,
            str(proposal.id),
            idempotency_key=f'activate-{uuid.uuid4()}',
            request_id=uuid.uuid4(),
        )

    def other_owner(self, tenant):
        user_model = get_user_model()
        owner = user_model.objects.create_user(
            username=f'other-owner-{uuid.uuid4().hex[:8]}',
            password=self.password,
        )
        Membership.objects.create(
            tenant=tenant,
            user=owner,
            role=Membership.Role.OWNER,
        )
        return owner

    def test_owner_sees_all_capabilities(self):
        capabilities = list_operations(self.principal(self.owner), self.context(self.owner))
        ids = {item['capability_id'] for item in capabilities}

        self.assertEqual(len(capabilities), 6)
        self.assertEqual(len(ids), 6)
        self.assertIn('module.activate', ids)
        self.assertIn('equipment.create', ids)
        self.assertIn('equipment.update', ids)
        self.assertIn('equipment.delete', ids)
        self.assertTrue(all(item['version'] == 1 for item in capabilities))

    def test_manager_sees_equipment_and_customer_but_not_module_activation(self):
        capabilities = list_operations(self.principal(self.manager), self.context(self.manager))
        ids = {item['capability_id'] for item in capabilities}

        self.assertIn('equipment.create', ids)
        self.assertIn('equipment.update', ids)
        self.assertIn('equipment.delete', ids)
        self.assertIn('customer.create', ids)
        self.assertNotIn('module.activate', ids)

    def test_staff_sees_no_capabilities(self):
        self.assertEqual(
            list_operations(self.principal(self.staff), self.context(self.staff)),
            [],
        )

    def test_available_operations_require_active_module(self):
        context = self.context(self.owner)
        capabilities = list_available_operations(self.principal(self.owner), context)
        ids = {item['capability_id'] for item in capabilities}
        self.assertNotIn('equipment.create', ids)
        self.assertIn('module.activate', ids)

        self.activate_module(self.owner, context)
        capabilities = list_available_operations(self.principal(self.owner), context)
        ids = {item['capability_id'] for item in capabilities}
        self.assertIn('equipment.create', ids)
        self.assertIn('equipment.delete', ids)

    def test_inactive_tenant_capabilities_are_hidden(self):
        other_tenant = Tenant.objects.create(name='Tenant B')
        owner = self.other_owner(other_tenant)
        capabilities = list_available_operations(
            self.principal(owner),
            self.context(owner, other_tenant),
        )
        ids = {item['capability_id'] for item in capabilities}
        self.assertNotIn('equipment.create', ids)
        self.assertNotIn('customer.create', ids)
        self.assertIn('module.activate', ids)

    def test_chat_lists_only_authorized_capabilities(self):
        self.activate_module(self.owner, self.context(self.owner))
        self.assertTrue(self.client.login(username='owner', password=self.password))
        response = self.client.post(
            reverse('chat'),
            {'message': 'list capabilities'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'equipment.create')
        self.assertContains(response, 'module.activate')

        self.client.logout()
        self.assertTrue(self.client.login(username='manager', password=self.password))
        response = self.client.post(
            reverse('chat'),
            {'message': 'list capabilities'},
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'equipment.delete')
        self.assertNotContains(response, 'module.activate')