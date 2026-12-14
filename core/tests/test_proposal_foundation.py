import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core.access import AccessDenied, Principal
from core.models import Approval, Customer, Execution, Membership, Proposal, Tenant
from core.proposals import (
    ExpiredProposal,
    ExecutionFailed,
    IdempotencyConflict,
    InvalidProposalState,
    ProposalNotFound,
    StaleApproval,
    approve_proposal,
    create_proposal,
    execute_proposal,
)
from core.services import resolve_user_tenant_context


class ProposalFoundationTests(TestCase):
    def setUp(self):
        self.owner = self._create_user('owner-a')
        self.manager = self._create_user('manager-a')
        self.staff = self._create_user('staff-a')
        self.tenant = Tenant.objects.create(name='Tenant A')

        self.owner_membership = Membership.objects.create(
            tenant=self.tenant,
            user=self.owner,
            role=Membership.Role.OWNER,
        )
        self.manager_membership = Membership.objects.create(
            tenant=self.tenant,
            user=self.manager,
            role=Membership.Role.MANAGER,
        )
        self.staff_membership = Membership.objects.create(
            tenant=self.tenant,
            user=self.staff,
            role=Membership.Role.STAFF,
        )

        self.owner_principal = Principal(pk=str(self.owner.pk))
        self.manager_principal = Principal(pk=str(self.manager.pk))
        self.staff_principal = Principal(pk=str(self.staff.pk))
        self.owner_context = resolve_user_tenant_context(self.owner, self.tenant.id)
        self.manager_context = resolve_user_tenant_context(self.manager, self.tenant.id)
        self.staff_context = resolve_user_tenant_context(self.staff, self.tenant.id)

    def _create_user(self, username: str):
        from django.contrib.auth import get_user_model

        return get_user_model().objects.create_user(username=username, password='test-only-password')

    def _pending_proposal(self, name: str = 'Acme') -> Proposal:
        return create_proposal(
            self.owner_principal,
            self.owner_context,
            operation='customer.create',
            payload={'name': name},
        )

    def test_proposal_does_not_create_business_record(self):
        proposal = self._pending_proposal()

        self.assertEqual(Customer.objects.count(), 0)
        self.assertEqual(proposal.status, Proposal.Status.PENDING)

    def test_execution_requires_approval(self):
        proposal = self._pending_proposal()

        with self.assertRaises(InvalidProposalState):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_approved_execution_creates_one_customer(self):
        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        result = execute_proposal(
            self.owner_principal,
            self.owner_context,
            str(proposal.id),
            idempotency_key='key-1',
            request_id=uuid.uuid4(),
        )

        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(Execution.objects.count(), 1)
        self.assertEqual(result['name'], 'Acme')
        self.assertEqual(Execution.objects.get(proposal=proposal).status, Execution.Status.SUCCEEDED)

    def test_replay_with_same_idempotency_key_returns_prior_result(self):
        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        first = execute_proposal(
            self.owner_principal,
            self.owner_context,
            str(proposal.id),
            idempotency_key='key-1',
            request_id=uuid.uuid4(),
        )
        second = execute_proposal(
            self.owner_principal,
            self.owner_context,
            str(proposal.id),
            idempotency_key='key-1',
            request_id=uuid.uuid4(),
        )

        self.assertEqual(first, second)
        self.assertEqual(Customer.objects.count(), 1)
        self.assertEqual(Execution.objects.count(), 1)

    def test_idempotency_key_cannot_be_reused_for_another_proposal(self):
        first = self._pending_proposal('First')
        approve_proposal(self.owner_principal, self.owner_context, str(first.id))
        execute_proposal(
            self.owner_principal,
            self.owner_context,
            str(first.id),
            idempotency_key='shared-key',
            request_id=uuid.uuid4(),
        )

        second = self._pending_proposal('Second')
        approve_proposal(self.owner_principal, self.owner_context, str(second.id))

        with self.assertRaises(IdempotencyConflict):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(second.id),
                idempotency_key='shared-key',
                request_id=uuid.uuid4(),
            )

    def test_changed_proposal_after_approval_is_stale(self):
        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        Proposal.objects.filter(pk=proposal.pk).update(
            payload={'name': 'Changed'},
            payload_hash='0' * 64,
        )

        with self.assertRaises(StaleApproval):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_proposal_payload_cannot_be_changed_after_creation(self):
        proposal = self._pending_proposal()
        proposal.payload = {'name': 'Changed'}
        with self.assertRaises(ValidationError):
            proposal.save()

    def test_revoked_membership_cannot_execute(self):
        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))
        self.owner_membership.revoke()

        with self.assertRaises(AccessDenied):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_staff_cannot_create_or_execute(self):
        with self.assertRaises(AccessDenied):
            create_proposal(
                self.staff_principal,
                self.staff_context,
                operation='customer.create',
                payload={'name': 'Staff Customer'},
            )

        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        with self.assertRaises(AccessDenied):
            execute_proposal(
                self.staff_principal,
                self.staff_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_manager_cannot_approve_owner_only_proposal(self):
        proposal = self._pending_proposal()

        with self.assertRaises(AccessDenied):
            approve_proposal(self.manager_principal, self.manager_context, str(proposal.id))

    def test_expired_proposal_cannot_execute(self):
        proposal = self._pending_proposal()
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))
        Proposal.objects.filter(pk=proposal.pk).update(
            expires_at=timezone.now() - timedelta(seconds=1),
        )

        with self.assertRaises(ExpiredProposal):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_cross_tenant_proposal_is_not_found(self):
        other_tenant = Tenant.objects.create(name='Tenant B')
        other_user = self._create_user('owner-b')
        Membership.objects.create(
            tenant=other_tenant,
            user=other_user,
            role=Membership.Role.OWNER,
        )
        other_principal = Principal(pk=str(other_user.pk))
        other_context = resolve_user_tenant_context(other_user, other_tenant.id)
        proposal = self._pending_proposal()

        with self.assertRaises(ProposalNotFound):
            approve_proposal(other_principal, other_context, str(proposal.id))
        with self.assertRaises(ProposalNotFound):
            execute_proposal(
                other_principal,
                other_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

    def test_failed_execution_is_recorded(self):
        proposal = create_proposal(
            self.owner_principal,
            self.owner_context,
            operation='customer.create',
            payload={'name': '   '},
        )
        approve_proposal(self.owner_principal, self.owner_context, str(proposal.id))

        with self.assertRaises(ExecutionFailed):
            execute_proposal(
                self.owner_principal,
                self.owner_context,
                str(proposal.id),
                idempotency_key='key-1',
                request_id=uuid.uuid4(),
            )

        self.assertEqual(Customer.objects.count(), 0)
        execution = Execution.objects.get(proposal=proposal)
        self.assertEqual(execution.status, Execution.Status.FAILED)
        self.assertTrue(execution.error)
        self.assertEqual(Proposal.objects.get(pk=proposal.pk).status, Proposal.Status.FAILED)

    def test_execution_idempotency_constraint_is_enforced(self):
        first = self._pending_proposal('First')
        approve_proposal(self.owner_principal, self.owner_context, str(first.id))
        execute_proposal(
            self.owner_principal,
            self.owner_context,
            str(first.id),
            idempotency_key='constraint-key',
            request_id=uuid.uuid4(),
        )

        second = self._pending_proposal('Second')
        approve_proposal(self.owner_principal, self.owner_context, str(second.id))

        with self.assertRaises(IntegrityError), transaction.atomic():
            Execution.objects.create(
                tenant=self.tenant,
                proposal=second,
                idempotency_key='constraint-key',
                request_id=uuid.uuid4(),
                status=Execution.Status.EXECUTING,
                payload_hash=second.payload_hash,
            )