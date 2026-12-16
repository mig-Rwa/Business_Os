import json

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Membership, ModuleDefinition, Proposal, Tenant


MODULE_DEFINITION = {
    'key': 'equipment',
    'label': 'Equipment',
    'schema_version': 1,
    'fields': [
        {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
        {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
        {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use']},
    ],
    'views': {'list': ['name', 'serial', 'status']},
    'access': {
        'read': ['owner', 'manager'],
        'create': ['owner', 'manager'],
        'update': ['owner', 'manager'],
    },
}


class ModuleUiTests(TestCase):
    def setUp(self):
        self.password = 'test-password-123'
        self.tenant = Tenant.objects.create(name='Tenant A')
        self.other_tenant = Tenant.objects.create(name='Tenant B')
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
        self.other_owner = user_model.objects.create_user(
            username='other-owner', password=self.password
        )

        Membership.objects.create(
            tenant=self.tenant, user=self.owner, role=Membership.Role.OWNER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.manager, role=Membership.Role.MANAGER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.staff, role=Membership.Role.STAFF
        )
        Membership.objects.create(
            tenant=self.other_tenant,
            user=self.other_owner,
            role=Membership.Role.OWNER,
        )

    def login(self, username):
        self.assertTrue(self.client.login(username=username, password=self.password))

    def test_owner_can_list_modules(self):
        self.login('owner')
        response = self.client.get(reverse('module_list'))
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Modules')

    def test_owner_can_create_module_draft(self):
        self.login('owner')
        response = self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )

        module = ModuleDefinition.objects.get(key='equipment')
        self.assertRedirects(
            response,
            reverse('module_preview', args=[str(module.id)]),
        )
        self.assertEqual(module.status, 'draft')
        self.assertEqual(len(module.definition_hash), 64)

    def test_invalid_json_creates_no_module(self):
        self.login('owner')
        response = self.client.post(
            reverse('module_create'),
            {'definition': '{'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid JSON')
        self.assertEqual(ModuleDefinition.objects.count(), 0)

    def test_manager_can_create_but_not_prepare_activation(self):
        self.login('manager')
        create_response = self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        self.assertRedirects(
            create_response,
            reverse('module_preview', args=[str(module.id)]),
        )

        preview = self.client.get(
            reverse('module_preview', args=[str(module.id)])
        )
        self.assertEqual(preview.status_code, 200)
        self.assertNotContains(preview, 'Prepare activation proposal')

        activate = self.client.post(
            reverse('module_activate', args=[str(module.id)])
        )
        self.assertRedirects(
            activate,
            reverse('module_preview', args=[str(module.id)]),
        )
        self.assertEqual(Proposal.objects.count(), 0)

    def test_owner_prepares_activation_proposal(self):
        self.login('owner')
        create_response = self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        activate = self.client.post(
            reverse('module_activate', args=[str(module.id)])
        )

        proposal = Proposal.objects.get(operation='module.activate')
        self.assertRedirects(
            activate,
            reverse('proposal_detail', args=[str(proposal.id)]),
        )
        self.assertEqual(proposal.status, Proposal.Status.PENDING)
        self.assertEqual(create_response.status_code, 302)

    def test_staff_cannot_open_module_ui(self):
        self.login('staff')
        self.assertEqual(
            self.client.get(reverse('module_list')).status_code,
            403,
        )
        self.assertEqual(
            self.client.get(reverse('module_create')).status_code,
            403,
        )

    def test_preview_is_tenant_scoped(self):
        self.login('owner')
        create_response = self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        self.login('other-owner')
        response = self.client.get(
            reverse('module_preview', args=[str(module.id)])
        )

        self.assertRedirects(response, reverse('module_list'))

    def test_owner_cannot_activate_foreign_draft(self):
        self.login('other-owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        foreign = ModuleDefinition.objects.get(key='equipment')

        self.login('owner')
        response = self.client.post(
            reverse('module_activate', args=[str(foreign.id)])
        )

        self.assertRedirects(response, reverse('module_list'))
        self.assertEqual(Proposal.objects.count(), 0)