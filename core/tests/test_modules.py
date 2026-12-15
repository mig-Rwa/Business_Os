import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase

from core.access import AccessDenied, Principal
from core.models import Membership, ModuleDefinition, Tenant
from core.modules import create_module_draft, preview_module_draft
from core.proposals import (
    ExecutionFailed,
    InvalidProposalState,
    approve_proposal,
    create_proposal,
    execute_proposal,
)
from core.services import resolve_user_tenant_context


MODULE_DEFINITION = {
    'key': 'equipment',
    'label': 'Equipment',
    'schema_version': 1,
    'fields': [
        {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
        {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
        {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
        {'key': 'next_service', 'type': 'date'},
    ],
    'views': {'list': ['name', 'serial', 'status', 'next_service']},
    'access': {
        'read': ['owner', 'manager'],
        'create': ['owner', 'manager'],
        'update': ['owner', 'manager'],
    },
}


class ModuleEngineTests(TestCase):
    def setUp(self):
        self.password = 'test-password-123'
        self.tenant = Tenant.objects.create(name='Tenant A')
        self.other_tenant = Tenant.objects.create(name='Tenant B')
        user_model = get_user_model()

        self.owner = user_model.objects.create_user(
            username='owner', password=self.password
        )
        self.owner_principal = Principal(pk=str(self.owner.pk))
        self.manager = user_model.objects.create_user(
            username='manager', password=self.password
        )
        self.manager_principal = Principal(pk=str(self.manager.pk))
        self.staff = user_model.objects.create_user(
            username='staff', password=self.password
        )
        self.staff_principal = Principal(pk=str(self.staff.pk))
        other_owner = user_model.objects.create_user(
            username='other-owner', password=self.password
        )
        self.other_owner = other_owner
        self.other_owner_principal = Principal(pk=str(other_owner.pk))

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
        Membership.objects.create(
            tenant=self.other_tenant,
            user=other_owner,
            role=Membership.Role.OWNER,
        )

    def context(self, user, tenant=None):
        return resolve_user_tenant_context(user, str((tenant or self.tenant).id))

    def test_draft_is_not_active_and_preview_is_bounded(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

        self.assertEqual(module.status, ModuleDefinition.Status.DRAFT)
        self.assertIsNone(module.activated_at)
        self.assertEqual(len(module.definition_hash), 64)

        preview = preview_module_draft(self.owner_principal, context, module.id)
        self.assertEqual(preview['key'], 'equipment')
        self.assertEqual(preview['status'], 'draft')
        self.assertEqual(preview['field_count'], 4)
        self.assertEqual(
            preview['required_fields'],
            ['name', 'serial'],
        )
        self.assertEqual(
            preview['views']['list'],
            ['name', 'serial', 'status', 'next_service'],
        )

    def test_duplicate_module_key_is_rejected(self):
        context = self.context(self.owner)
        create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

        with self.assertRaisesRegex(ValueError, 'already exists'):
            create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

    def test_invalid_definitions_are_rejected(self):
        context = self.context(self.owner)

        invalid_cases = {
            'unknown top-level key': {**MODULE_DEFINITION, 'executable_code': 'print(1)'},
            'unsupported field type': {
                **MODULE_DEFINITION,
                'fields': [
                    {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
                    {'key': 'code', 'type': 'python'},
                ],
            },
            'string missing max_length': {
                **MODULE_DEFINITION,
                'fields': [
                    {'key': 'name', 'type': 'string', 'required': True},
                    {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
                    {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
                    {'key': 'next_service', 'type': 'date'},
                ],
            },
            'duplicate enum options': {
                **MODULE_DEFINITION,
                'fields': [
                    {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
                    {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
                    {'key': 'status', 'type': 'enum', 'options': ['available', 'available', 'maintenance']},
                    {'key': 'next_service', 'type': 'date'},
                ],
            },
            'unsupported reference target': {
                **MODULE_DEFINITION,
                'fields': [
                    {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
                    {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
                    {'key': 'customer', 'type': 'reference', 'target': 'native.supplier'},
                    {'key': 'next_service', 'type': 'date'},
                ],
            },
            'duplicate field key': {
                **MODULE_DEFINITION,
                'fields': [
                    {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
                    {'key': 'name', 'type': 'string', 'required': True, 'max_length': 120},
                    {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
                    {'key': 'next_service', 'type': 'date'},
                ],
            },
        }

        for label, definition in invalid_cases.items():
            with self.subTest(case=label):
                with self.assertRaises(ValueError):
                    create_module_draft(self.owner_principal, context, definition)

    def test_staff_cannot_create_module_draft(self):
        context = self.context(self.staff)

        with self.assertRaises(AccessDenied):
            create_module_draft(self.staff_principal, context, MODULE_DEFINITION)

    def test_manager_cannot_propose_module_activation(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)
        manager_context = self.context(self.manager)

        with self.assertRaises(AccessDenied):
            create_proposal(
                self.manager_principal,
                manager_context,
                operation='module.activate',
                payload={'definition_id': str(module.id)},
                target_type='module',
                target_id=str(module.id),
            )

    def test_approval_and_execution_activate_module(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

        proposal = create_proposal(
            self.owner_principal,
            context,
            operation='module.activate',
            payload={'definition_id': str(module.id)},
            target_type='module',
            target_id=str(module.id),
        )
        approve_proposal(self.owner_principal, context, str(proposal.id))
        result = execute_proposal(
            self.owner_principal,
            context,
            str(proposal.id),
            idempotency_key='activate-module-1',
            request_id=uuid.uuid4(),
        )

        self.assertEqual(result['module_id'], str(module.id))
        self.assertEqual(result['status'], 'active')

        module.refresh_from_db()
        self.assertEqual(module.status, ModuleDefinition.Status.ACTIVE)
        self.assertIsNotNone(module.activated_at)

    def test_execution_without_approval_does_not_activate(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

        proposal = create_proposal(
            self.owner_principal,
            context,
            operation='module.activate',
            payload={'definition_id': str(module.id)},
            target_type='module',
            target_id=str(module.id),
        )

        with self.assertRaises(InvalidProposalState):
            execute_proposal(
                self.owner_principal,
                context,
                str(proposal.id),
                idempotency_key='activate-module-no-approval',
                request_id=uuid.uuid4(),
            )

        module.refresh_from_db()
        self.assertEqual(module.status, ModuleDefinition.Status.DRAFT)

    def test_tampered_definition_hash_blocks_activation(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)

        module.definition = {
            **module.definition,
            'label': 'Tampered Equipment',
        }
        module.save()

        proposal = create_proposal(
            self.owner_principal,
            context,
            operation='module.activate',
            payload={'definition_id': str(module.id)},
            target_type='module',
            target_id=str(module.id),
        )
        approve_proposal(self.owner_principal, context, str(proposal.id))

        with self.assertRaisesRegex(ExecutionFailed, 'hash mismatch'):
            execute_proposal(
                self.owner_principal,
                context,
                str(proposal.id),
                idempotency_key='activate-module-tampered',
                request_id=uuid.uuid4(),
            )

        module.refresh_from_db()
        self.assertEqual(module.status, ModuleDefinition.Status.DRAFT)

    def test_preview_is_tenant_scoped(self):
        context = self.context(self.owner)
        module = create_module_draft(self.owner_principal, context, MODULE_DEFINITION)
        other_context = self.context(self.other_owner, self.other_tenant)

        with self.assertRaisesRegex(ValueError, 'not found'):
            preview_module_draft(self.other_owner_principal, other_context, module.id)