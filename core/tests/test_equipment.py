import uuid

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.access import AccessDenied, Principal
from core.equipment import equipment_counts, list_equipment
from core.models import (
    Customer,
    Equipment,
    Membership,
    ModuleDefinition,
    Proposal,
    Tenant,
)
from core.modules import create_module_draft
from core.proposals import (
    ExecutionFailed,
    approve_proposal,
    create_proposal,
    execute_proposal,
)
from core.services import resolve_user_tenant_context


EQUIPMENT_DEFINITION = {
    'key': 'equipment',
    'label': 'Equipment',
    'schema_version': 1,
    'fields': [
        {'key': 'name', 'type': 'string', 'required': True, 'max_length': 160},
        {'key': 'serial', 'type': 'string', 'required': True, 'unique': True, 'max_length': 64},
        {'key': 'status', 'type': 'enum', 'options': ['available', 'in_use', 'maintenance']},
        {'key': 'next_service', 'type': 'date'},
        {'key': 'customer', 'type': 'reference', 'target': 'native.customer'},
    ],
    'views': {'list': ['name', 'serial', 'status', 'next_service', 'customer']},
    'access': {
        'read': ['owner', 'manager'],
        'create': ['owner', 'manager'],
        'update': ['owner', 'manager'],
    },
}


class EquipmentTests(TestCase):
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

    def activate_equipment_module(self, user, context):
        principal = Principal(pk=str(user.pk))
        module = create_module_draft(principal, context, EQUIPMENT_DEFINITION)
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
            idempotency_key=f'activate-equipment-{uuid.uuid4()}',
            request_id=uuid.uuid4(),
        )
        return module

    def create_equipment(self, user, context, payload, idempotency_key):
        principal = Principal(pk=str(user.pk))
        proposal = create_proposal(
            principal,
            context,
            operation='equipment.create',
            payload=payload,
            target_type='equipment',
        )
        approve_proposal(principal, context, str(proposal.id))
        return execute_proposal(
            principal,
            context,
            str(proposal.id),
            idempotency_key=idempotency_key,
            request_id=uuid.uuid4(),
        )

    def test_creates_equipment_with_typed_customer_and_date(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        customer = Customer.objects.create(tenant=self.tenant, name='Acme')

        result = self.create_equipment(
            self.owner,
            context,
            {
                'name': 'Forklift',
                'serial': 'FLT-001',
                'status': 'in_use',
                'next_service': '2027-01-15',
                'customer': str(customer.id),
            },
            'create-equipment-1',
        )

        self.assertEqual(result['serial'], 'FLT-001')
        equipment = Equipment.objects.get(serial='FLT-001')
        self.assertEqual(equipment.tenant, self.tenant)
        self.assertEqual(equipment.customer, customer)
        self.assertEqual(equipment.next_service_date.isoformat(), '2027-01-15')
        self.assertEqual(equipment.status, 'in_use')

    def test_duplicate_serial_is_rejected_without_partial_record(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'create-equipment-dup-1',
        )

        with self.assertRaisesRegex(ExecutionFailed, 'serial already exists'):
            self.create_equipment(
                self.owner,
                context,
                {'name': 'Another Forklift', 'serial': 'FLT-001'},
                'create-equipment-dup-2',
            )

        self.assertEqual(Equipment.objects.filter(tenant=self.tenant, serial='FLT-001').count(), 1)

    def test_invalid_date_is_rejected_without_partial_record(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)

        with self.assertRaisesRegex(ExecutionFailed, 'valid date'):
            self.create_equipment(
                self.owner,
                context,
                {
                    'name': 'Bad Equipment',
                    'serial': 'BAD-001',
                    'next_service': '2027-13-01',
                },
                'create-equipment-bad-date',
            )

        self.assertEqual(Equipment.objects.count(), 0)

    def test_cross_tenant_customer_reference_is_rejected(self):
        context = self.context(self.owner)
        other_context = self.context(self.other_owner, self.other_tenant)
        self.activate_equipment_module(self.owner, context)
        self.activate_equipment_module(self.other_owner, other_context)
        foreign_customer = Customer.objects.create(
            tenant=self.other_tenant,
            name='Foreign Customer',
        )

        with self.assertRaisesRegex(ExecutionFailed, 'Reference customer not found'):
            self.create_equipment(
                self.owner,
                context,
                {
                    'name': 'Leased Equipment',
                    'serial': 'LT-001',
                    'customer': str(foreign_customer.id),
                },
                'create-equipment-foreign-customer',
            )

        self.assertEqual(Equipment.objects.count(), 0)

    def test_counts_are_tenant_scoped(self):
        context = self.context(self.owner)
        other_context = self.context(self.other_owner, self.other_tenant)
        self.activate_equipment_module(self.owner, context)
        self.activate_equipment_module(self.other_owner, other_context)

        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001', 'status': 'available'},
            'count-1',
        )
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Truck', 'serial': 'TRK-001', 'status': 'in_use'},
            'count-2',
        )
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Generator', 'serial': 'GEN-001', 'status': 'maintenance'},
            'count-3',
        )
        self.create_equipment(
            self.other_owner,
            other_context,
            {'name': 'Foreign Pump', 'serial': 'PMP-001', 'status': 'available'},
            'count-4',
        )

        counts = equipment_counts(self.owner_principal, context)
        self.assertEqual(counts['total'], 3)
        self.assertEqual(
            counts['by_status'],
            {
                'available': 1,
                'in_use': 1,
                'maintenance': 1,
            },
        )

        available = list_equipment(self.owner_principal, context, status='available')
        self.assertEqual(available['total'], 1)
        self.assertEqual(available['items'][0]['serial'], 'FLT-001')

    def test_chat_prepares_equipment_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.assertTrue(
            self.client.login(username='owner', password=self.password)
        )

        response = self.client.post(
            reverse('chat'),
            {
                'message': (
                    'create equipment Forklift serial FLT-001 status in_use '
                    'next service 2027-01-15'
                ),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'proposal')
        self.assertFalse(
            Equipment.objects.filter(tenant=self.tenant, serial='FLT-001').exists()
        )
        self.assertTrue(
            Proposal.objects.filter(
                operation='equipment.create',
                status=Proposal.Status.PENDING,
            ).exists()
        )

    def test_chat_rejects_duplicate_serial_before_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'chat-dup-1',
        )
        self.assertTrue(
            self.client.login(username='owner', password=self.password)
        )

        response = self.client.post(
            reverse('chat'),
            {'message': 'create equipment Other serial FLT-001'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'could not prepare')
        self.assertContains(response, 'serial already exists')

    def test_chat_rejects_invalid_date_before_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.assertTrue(
            self.client.login(username='owner', password=self.password)
        )

        response = self.client.post(
            reverse('chat'),
            {'message': 'create equipment Bad serial BAD-001 next service 2027-13-01'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'could not prepare')
        self.assertContains(response, 'valid date')
        self.assertEqual(Equipment.objects.count(), 0)

    def test_chat_lists_equipment_and_counts(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001', 'status': 'in_use'},
            'chat-list-1',
        )
        self.assertTrue(
            self.client.login(username='owner', password=self.password)
        )

        list_response = self.client.post(reverse('chat'), {'message': 'list equipment'})
        self.assertContains(list_response, 'Forklift')
        self.assertContains(list_response, 'FLT-001')

        count_response = self.client.post(reverse('chat'), {'message': 'equipment counts'})
        self.assertContains(count_response, '1 total')
        self.assertContains(count_response, 'in use 1')

    def test_staff_cannot_create_equipment_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        staff_context = self.context(self.staff)

        with self.assertRaises(AccessDenied):
            create_proposal(
                self.staff_principal,
                staff_context,
                operation='equipment.create',
                payload={'name': 'Staff Equipment', 'serial': 'STAFF-001'},
                target_type='equipment',
            )

    def test_equipment_dashboard_shows_scoped_records_and_counts(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001', 'status': 'available'},
            'dash-1',
        )
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Truck', 'serial': 'TRK-001', 'status': 'in_use'},
            'dash-2',
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.get(reverse('equipment_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '2 total')
        self.assertContains(response, 'Forklift')
        self.assertContains(response, 'FLT-001')
        self.assertContains(response, 'Truck')
        self.assertContains(response, 'TRK-001')

    def test_equipment_dashboard_filters_by_status(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001', 'status': 'available'},
            'dash-filter-1',
        )
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Truck', 'serial': 'TRK-001', 'status': 'in_use'},
            'dash-filter-2',
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.get(
            reverse('equipment_list'),
            {'status': 'in_use'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Truck')
        self.assertNotContains(response, 'Forklift')

    def test_equipment_dashboard_is_tenant_scoped(self):
        context = self.context(self.owner)
        other_context = self.context(self.other_owner, self.other_tenant)
        self.activate_equipment_module(self.owner, context)
        self.activate_equipment_module(self.other_owner, other_context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Local Forklift', 'serial': 'FLT-001'},
            'dash-local',
        )
        self.create_equipment(
            self.other_owner,
            other_context,
            {'name': 'Foreign Pump', 'serial': 'PMP-001'},
            'dash-foreign',
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.get(reverse('equipment_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Local Forklift')
        self.assertNotContains(response, 'Foreign Pump')
        self.assertNotContains(response, 'PMP-001')

    def test_equipment_dashboard_requires_login(self):
        response = self.client.get(reverse('equipment_list'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_staff_cannot_access_equipment_dashboard(self):
        self.assertTrue(self.client.login(username='staff', password=self.password))

        response = self.client.get(reverse('equipment_list'))

        self.assertEqual(response.status_code, 403)

    def test_equipment_create_form_prepares_and_executes_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_propose'),
            {
                'name': 'Forklift',
                'serial': 'FLT-001',
                'status': 'in_use',
                'next_service': '2027-02-01',
                'customer': '',
            },
        )

        self.assertEqual(response.status_code, 302)
        proposal = Proposal.objects.get(
            operation='equipment.create',
            status=Proposal.Status.PENDING,
        )
        approve_proposal(self.owner_principal, context, str(proposal.id))
        execute_proposal(
            self.owner_principal,
            context,
            str(proposal.id),
            idempotency_key='form-create-1',
            request_id=uuid.uuid4(),
        )

        equipment = Equipment.objects.get(serial='FLT-001')
        self.assertEqual(equipment.name, 'Forklift')
        self.assertEqual(equipment.status, 'in_use')
        self.assertEqual(equipment.next_service_date.isoformat(), '2027-02-01')

    def test_equipment_create_form_rejects_duplicate_serial(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'form-dup-1',
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_propose'),
            {
                'name': 'Another Forklift',
                'serial': 'FLT-001',
                'status': 'available',
                'next_service': '',
                'customer': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'serial already exists')
        self.assertEqual(
            Proposal.objects.filter(
                operation='equipment.create',
                status=Proposal.Status.PENDING,
            ).count(),
            0,
        )

    def test_equipment_update_form_updates_record(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        customer = Customer.objects.create(tenant=self.tenant, name='Acme')
        equipment = Equipment.objects.create(
            tenant=self.tenant,
            module_definition=ModuleDefinition.objects.get(
                tenant=self.tenant,
                key='equipment',
                status=ModuleDefinition.Status.ACTIVE,
            ),
            name='Old Forklift',
            serial='FLT-001',
            status='available',
            created_by=Membership.objects.get(user=self.owner, tenant=self.tenant),
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_update_propose', kwargs={'equipment_id': str(equipment.id)}),
            {
                'name': 'New Forklift',
                'serial': 'FLT-001',
                'status': 'in_use',
                'next_service': '2027-03-01',
                'customer': str(customer.id),
            },
        )

        self.assertEqual(response.status_code, 302)
        proposal = Proposal.objects.get(
            operation='equipment.update',
            status=Proposal.Status.PENDING,
        )
        manager_context = self.context(self.manager)
        approve_proposal(self.manager_principal, manager_context, str(proposal.id))
        execute_proposal(
            self.manager_principal,
            manager_context,
            str(proposal.id),
            idempotency_key='form-update-1',
            request_id=uuid.uuid4(),
        )

        equipment.refresh_from_db()
        self.assertEqual(equipment.name, 'New Forklift')
        self.assertEqual(equipment.status, 'in_use')
        self.assertEqual(equipment.next_service_date.isoformat(), '2027-03-01')
        self.assertEqual(equipment.customer, customer)

    def test_equipment_update_form_rejects_duplicate_serial(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'form-dup-update-1',
        )
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Other Forklift', 'serial': 'FLT-002'},
            'form-dup-update-2',
        )
        first = Equipment.objects.get(serial='FLT-001')
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_update_propose', kwargs={'equipment_id': str(first.id)}),
            {
                'name': 'Forklift',
                'serial': 'FLT-002',
                'status': 'available',
                'next_service': '',
                'customer': '',
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'serial already exists')
        self.assertEqual(
            Proposal.objects.filter(operation='equipment.update').count(),
            0,
        )

    def test_equipment_update_form_rejects_cross_tenant_customer(self):
        context = self.context(self.owner)
        other_context = self.context(self.other_owner, self.other_tenant)
        self.activate_equipment_module(self.owner, context)
        self.activate_equipment_module(self.other_owner, other_context)
        foreign_customer = Customer.objects.create(
            tenant=self.other_tenant,
            name='Foreign Customer',
        )
        equipment = Equipment.objects.create(
            tenant=self.tenant,
            module_definition=ModuleDefinition.objects.get(
                tenant=self.tenant,
                key='equipment',
                status=ModuleDefinition.Status.ACTIVE,
            ),
            name='Forklift',
            serial='FLT-001',
            status='available',
            created_by=Membership.objects.get(user=self.owner, tenant=self.tenant),
        )
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_update_propose', kwargs={'equipment_id': str(equipment.id)}),
            {
                'name': 'Forklift',
                'serial': 'FLT-001',
                'status': 'available',
                'next_service': '',
                'customer': str(foreign_customer.id),
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Reference customer not found')
        self.assertEqual(
            Proposal.objects.filter(operation='equipment.update').count(),
            0,
        )

    def test_staff_cannot_open_equipment_forms(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        equipment = Equipment.objects.create(
            tenant=self.tenant,
            module_definition=ModuleDefinition.objects.get(
                tenant=self.tenant,
                key='equipment',
                status=ModuleDefinition.Status.ACTIVE,
            ),
            name='Forklift',
            serial='FLT-001',
            status='available',
            created_by=Membership.objects.get(user=self.owner, tenant=self.tenant),
        )
        self.assertTrue(self.client.login(username='staff', password=self.password))

        create_response = self.client.get(reverse('equipment_propose'))
        update_response = self.client.get(
            reverse('equipment_update_propose', kwargs={'equipment_id': str(equipment.id)})
        )

        self.assertEqual(create_response.status_code, 403)
        self.assertEqual(update_response.status_code, 403)

    def test_equipment_delete_form_prepares_and_executes_owner_approved_proposal(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'form-delete-1',
        )
        equipment = Equipment.objects.get(serial='FLT-001')
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_delete_propose', kwargs={'equipment_id': str(equipment.id)})
        )

        self.assertEqual(response.status_code, 302)
        proposal = Proposal.objects.get(
            operation='equipment.delete',
            status=Proposal.Status.PENDING,
        )
        approve_proposal(self.owner_principal, context, str(proposal.id))
        execute_proposal(
            self.owner_principal,
            context,
            str(proposal.id),
            idempotency_key='form-delete-exec-1',
            request_id=uuid.uuid4(),
        )

        self.assertFalse(Equipment.objects.filter(id=equipment.id).exists())

    def test_equipment_delete_form_is_tenant_scoped(self):
        context = self.context(self.owner)
        other_context = self.context(self.other_owner, self.other_tenant)
        self.activate_equipment_module(self.owner, context)
        self.activate_equipment_module(self.other_owner, other_context)
        self.create_equipment(
            self.other_owner,
            other_context,
            {'name': 'Foreign Forklift', 'serial': 'FLT-999'},
            'form-delete-foreign',
        )
        foreign = Equipment.objects.get(serial='FLT-999')
        self.assertTrue(self.client.login(username='owner', password=self.password))

        response = self.client.post(
            reverse('equipment_delete_propose', kwargs={'equipment_id': str(foreign.id)})
        )

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Equipment.objects.filter(id=foreign.id).exists())

    def test_staff_cannot_request_equipment_deletion(self):
        context = self.context(self.owner)
        self.activate_equipment_module(self.owner, context)
        self.create_equipment(
            self.owner,
            context,
            {'name': 'Forklift', 'serial': 'FLT-001'},
            'form-delete-staff',
        )
        equipment = Equipment.objects.get(serial='FLT-001')
        self.assertTrue(self.client.login(username='staff', password=self.password))

        response = self.client.get(
            reverse('equipment_delete_propose', kwargs={'equipment_id': str(equipment.id)})
        )

        self.assertEqual(response.status_code, 403)