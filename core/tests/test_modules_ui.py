import json
import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.access import Principal
from core.models import (
    AuditEvent,
    Membership,
    ModuleDefinition,
    ModuleDefinitionVersion,
    Proposal,
    Tenant,
)
from core.proposals import approve_proposal, create_proposal, execute_proposal
from core.services import resolve_user_tenant_context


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

    def test_owner_can_edit_draft_and_rehash(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        old_hash = module.definition_hash

        edited = {
            **MODULE_DEFINITION,
            'label': 'Equipment Fleet',
            'fields': [
                {'key': 'name', 'type': 'string', 'required': True, 'max_length': 200},
                {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
                {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
            ],
        }
        response = self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': json.dumps(edited)},
        )

        module.refresh_from_db()
        self.assertRedirects(
            response,
            reverse('module_preview', args=[str(module.id)]),
        )
        self.assertEqual(module.label, 'Equipment Fleet')
        self.assertNotEqual(old_hash, module.definition_hash)
        self.assertEqual(module.definition['fields'][0]['max_length'], 200)

    def test_manager_can_edit_draft(self):
        self.login('manager')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        edited = {**MODULE_DEFINITION, 'label': 'Manager Equipment'}
        response = self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': json.dumps(edited)},
        )

        module.refresh_from_db()
        self.assertRedirects(
            response,
            reverse('module_preview', args=[str(module.id)]),
        )
        self.assertEqual(module.label, 'Manager Equipment')

    def test_active_module_cannot_be_edited(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        principal = Principal(pk=str(self.owner.pk))
        context = resolve_user_tenant_context(self.owner, str(self.tenant.id))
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
            idempotency_key='activate-for-edit-test',
            request_id=uuid.uuid4(),
        )
        module.refresh_from_db()
        self.assertEqual(module.status, 'active')

        response = self.client.get(
            reverse('module_edit', args=[str(module.id)])
        )
        self.assertRedirects(
            response,
            reverse('module_preview', args=[str(module.id)]),
            fetch_redirect_response=False,
        )
        preview = self.client.get(
            reverse('module_preview', args=[str(module.id)])
        )
        self.assertContains(preview, 'Active modules cannot be edited')
        self.assertNotContains(preview, 'Edit draft')

    def test_staff_cannot_open_edit(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        self.login('staff')
        response = self.client.get(
            reverse('module_edit', args=[str(module.id)])
        )
        self.assertEqual(response.status_code, 403)

    def test_foreign_tenant_edit_blocked(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        owner_module = ModuleDefinition.objects.get(key='equipment')

        self.login('other-owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        foreign = ModuleDefinition.objects.get(
            key='equipment',
            tenant=self.other_tenant,
        )
        old_hash = foreign.definition_hash

        self.login('owner')
        response = self.client.get(
            reverse('module_edit', args=[str(foreign.id)])
        )

        self.assertRedirects(response, reverse('module_list'))
        foreign.refresh_from_db()
        self.assertEqual(foreign.definition_hash, old_hash)
        self.assertNotEqual(owner_module.id, foreign.id)

    def test_invalid_json_keeps_draft(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        old_hash = module.definition_hash

        response = self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': '{'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Invalid JSON')
        module.refresh_from_db()
        self.assertEqual(module.definition_hash, old_hash)

    def activate_module(self, module):
        principal = Principal(pk=str(self.owner.pk))
        context = resolve_user_tenant_context(self.owner, str(self.tenant.id))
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

    def test_owner_can_delete_draft(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        response = self.client.post(
            reverse('module_delete', args=[str(module.id)])
        )

        self.assertRedirects(response, reverse('module_list'))
        self.assertFalse(
            ModuleDefinition.objects.filter(id=module.id).exists()
        )
        self.assertTrue(
            AuditEvent.objects.filter(
                operation='module.draft.delete',
                resource_id=str(module.id),
            ).exists()
        )

    def test_staff_cannot_open_delete(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')

        self.login('staff')
        response = self.client.get(
            reverse('module_delete', args=[str(module.id)])
        )
        self.assertEqual(response.status_code, 403)

    def test_active_module_cannot_be_deleted(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        self.activate_module(module)

        response = self.client.post(
            reverse('module_delete', args=[str(module.id)])
        )
        self.assertRedirects(
            response,
            reverse('module_preview', args=[str(module.id)]),
        )
        module.refresh_from_db()
        self.assertEqual(module.status, 'active')

    def test_foreign_tenant_delete_blocked(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        self.login('other-owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        foreign = ModuleDefinition.objects.get(
            key='equipment',
            tenant=self.other_tenant,
        )

        self.login('owner')
        response = self.client.post(
            reverse('module_delete', args=[str(foreign.id)])
        )

        self.assertRedirects(response, reverse('module_list'))
        self.assertTrue(
            ModuleDefinition.objects.filter(id=foreign.id).exists()
        )

    def test_edit_creates_version_history(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        old_hash = module.definition_hash

        edited = {
            **MODULE_DEFINITION,
            'label': 'Equipment Fleet',
            'fields': [
                {'key': 'name', 'type': 'string', 'required': True, 'max_length': 200},
                {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
                {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
            ],
        }
        self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': json.dumps(edited)},
        )
        module.refresh_from_db()
        versions = list(module.versions.order_by('version'))

        self.assertEqual(len(versions), 2)
        self.assertEqual(versions[0].definition_hash, old_hash)
        self.assertEqual(versions[1].definition_hash, module.definition_hash)

    def test_delete_cascades_versions(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': json.dumps({**MODULE_DEFINITION, 'label': 'Edited'})},
        )

        self.client.post(reverse('module_delete', args=[str(module.id)]))

        self.assertFalse(
            ModuleDefinitionVersion.objects.filter(module_id=module.id).exists()
        )

    def test_preview_shows_version_history(self):
        self.login('owner')
        self.client.post(
            reverse('module_create'),
            {'definition': json.dumps(MODULE_DEFINITION)},
        )
        module = ModuleDefinition.objects.get(key='equipment')
        self.client.post(
            reverse('module_edit', args=[str(module.id)]),
            {'definition': json.dumps({**MODULE_DEFINITION, 'label': 'Edited'})},
        )
        module.refresh_from_db()
        latest_hash = module.versions.order_by('-version').first().definition_hash

        preview = self.client.get(
            reverse('module_preview', args=[str(module.id)])
        )
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, 'Version history')
        self.assertContains(preview, latest_hash)