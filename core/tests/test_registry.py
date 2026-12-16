from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.access import Principal
from core.models import Membership, Tenant
from core.registry import list_operations
from core.services import resolve_user_tenant_context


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

    def context(self, user):
        return resolve_user_tenant_context(user, str(self.tenant.id))

    def principal(self, user):
        return Principal(pk=str(user.pk))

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

    def test_chat_lists_only_authorized_capabilities(self):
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