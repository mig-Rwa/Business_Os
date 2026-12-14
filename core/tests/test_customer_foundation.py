import uuid

from django.test import TestCase

from core.access import Principal
from core.customers import get_customer, list_customers
from core.models import Customer, Execution, Membership, Proposal, Tenant
from core.operations import get_operation
from core.proposals import ExecutionFailed, approve_proposal, create_proposal, execute_proposal
from core.services import resolve_user_tenant_context


class CustomerFoundationTests(TestCase):
    def setUp(self):
        self.owner = self._user('owner-a')
        self.manager = self._user('manager-a')
        self.tenant = Tenant.objects.create(name='Tenant A')
        self.other_tenant = Tenant.objects.create(name='Tenant B')
        self.other_owner_user = self._user('owner-b')

        self.owner_membership = Membership.objects.create(
            tenant=self.tenant, user=self.owner, role=Membership.Role.OWNER
        )
        self.manager_membership = Membership.objects.create(
            tenant=self.tenant, user=self.manager, role=Membership.Role.MANAGER
        )
        self.other_owner_membership = Membership.objects.create(
            tenant=self.other_tenant,
            user=self.other_owner_user,
            role=Membership.Role.OWNER,
        )

        self.owner_principal = Principal(pk=str(self.owner.pk))
        self.manager_principal = Principal(pk=str(self.manager.pk))
        self.other_owner_principal = Principal(pk=str(self.other_owner_user.pk))
        self.owner_context = resolve_user_tenant_context(self.owner, self.tenant.id)
        self.manager_context = resolve_user_tenant_context(self.manager, self.tenant.id)
        self.other_owner_context = resolve_user_tenant_context(
            self.other_owner_user,
            self.other_tenant.id,
        )

    def _user(self, username: str):
        from django.contrib.auth import get_user_model

        return get_user_model().objects.create_user(username=username, password='test-only-password')

    def _create_customer(self, name: str, tenant=None) -> Customer:
        return Customer.objects.create(
            tenant=tenant or self.tenant,
            name=name,
        )

    def _proposal(self, operation: str, payload: dict, target_id: str | None = None):
        return create_proposal(
            self.owner_principal,
            self.owner_context,
            operation=operation,
            payload=payload,
            target_id=target_id,
        )

    def test_list_and_search_are_tenant_scoped(self):
        self._create_customer('Alpha')
        self._create_customer('Beta')
        self._create_customer('Other', self.other_tenant)

        result = list_customers(self.owner_principal, self.owner_context)
        self.assertEqual(result['total'], 2)
        self.assertEqual({item['name'] for item in result['items']}, {'Alpha', 'Beta'})

        searched = list_customers(
            self.owner_principal,
            self.owner_context,
            query='alp',
        )
        self.assertEqual(searched['total'], 1)
        self.assertEqual(searched['items'][0]['name'], 'Alpha')

    def test_update_customer_requires_approval_and_is_scoped(self):
        customer = self._create_customer('Old Name')
        proposal = self._proposal(
            'customer.update',
            {'customer_id': str(customer.id), 'name': 'New Name'},
            target_id=str(customer.id),
        )
        approve_proposal(self.manager_principal, self.manager_context, str(proposal.id))

        result = execute_proposal(
            self.manager_principal,
            self.manager_context,
            str(proposal.id),
            idempotency_key='update-1',
            request_id=uuid.uuid4(),
        )

        self.assertEqual(result['name'], 'New Name')
        customer.refresh_from_db()
        self.assertEqual(customer.name, 'New Name')
        self.assertEqual(Execution.objects.get(proposal=proposal).status, Execution.Status.SUCCEEDED)

    def test_duplicate_customer_is_rejected_without_partial_record(self):
        self._create_customer('Duplicate')

        proposal = self._proposal('customer.create', {'name': 'Duplicate'})
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        with self.assertRaises(ExecutionFailed):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='duplicate-1',
                request_id=uuid.uuid4(),
            )

        self.assertEqual(Customer.objects.filter(tenant=self.tenant).count(), 1)
        execution = Execution.objects.get(proposal=proposal)
        self.assertEqual(execution.status, Execution.Status.FAILED)
        self.assertEqual(Proposal.objects.get(pk=proposal.pk).status, Proposal.Status.FAILED)

    def test_cross_tenant_customer_is_not_found(self):
        other_customer = self._create_customer('Other Tenant', self.other_tenant)

        with self.assertRaises(ValueError):
            get_customer(self.owner_principal, self.owner_context, str(other_customer.id))

        proposal = self._proposal(
            'customer.update',
            {'customer_id': str(other_customer.id), 'name': 'Hijacked'},
            target_id=str(other_customer.id),
        )
        approve_proposal(self.manager_principal, self.manager_context, str(proposal.id))

        with self.assertRaises(ExecutionFailed):
            execute_proposal(
                self.manager_principal,
                self.manager_context,
                str(proposal.id),
                idempotency_key='cross-tenant-1',
                request_id=uuid.uuid4(),
            )
        other_customer.refresh_from_db()
        self.assertEqual(other_customer.name, 'Other Tenant')

    def test_operation_registry_has_required_customer_operations(self):
        self.assertEqual(get_operation('customer.create').target_type, 'customer')
        self.assertEqual(get_operation('customer.update').target_type, 'customer')