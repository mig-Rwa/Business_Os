import re

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from core.models import Customer, Membership, Proposal, Tenant


class WebFoundationTests(TestCase):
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

        Membership.objects.create(
            tenant=self.tenant, user=self.owner, role=Membership.Role.OWNER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.manager, role=Membership.Role.MANAGER
        )
        Membership.objects.create(
            tenant=self.tenant, user=self.staff, role=Membership.Role.STAFF
        )
        other_owner = user_model.objects.create_user(
            username='other-owner', password=self.password
        )
        Membership.objects.create(
            tenant=self.other_tenant,
            user=other_owner,
            role=Membership.Role.OWNER,
        )

    def login(self, username='owner'):
        self.assertTrue(self.client.login(username=username, password=self.password))

    def test_dashboard_requires_login(self):
        response = self.client.get(reverse('dashboard'))

        self.assertEqual(response.status_code, 302)
        self.assertIn('/accounts/login/', response.url)

    def test_customer_list_is_tenant_scoped(self):
        Customer.objects.create(tenant=self.tenant, name='Alpha')
        Customer.objects.create(tenant=self.tenant, name='Beta')
        Customer.objects.create(tenant=self.other_tenant, name='Other Tenant')

        self.login()
        response = self.client.get(reverse('customer_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Alpha')
        self.assertContains(response, 'Beta')
        self.assertNotContains(response, 'Other Tenant')

    def test_chat_prepares_create_proposal_without_changing_data(self):
        self.login()
        response = self.client.post(
            reverse('chat'),
            {'message': 'create customer Acme'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'proposal')
        self.assertTrue(
            Proposal.objects.filter(
                operation='customer.create',
                status=Proposal.Status.PENDING,
            ).exists()
        )
        self.assertEqual(Customer.objects.count(), 0)

    def test_proposal_approve_and_execute_creates_customer(self):
        self.login()
        response = self.client.post(
            reverse('customer_propose'),
            {'name': 'Beta'},
        )
        self.assertEqual(response.status_code, 302)

        proposal = Proposal.objects.get(operation='customer.create', status=Proposal.Status.PENDING)
        approve_url = reverse('proposal_approve', kwargs={'proposal_id': str(proposal.id)})
        self.client.post(approve_url)

        detail = self.client.get(
            reverse('proposal_detail', kwargs={'proposal_id': str(proposal.id)})
        )
        self.assertEqual(detail.status_code, 200)
        idempotency_match = re.search(
            rb'name="idempotency_key" value="([^"]+)"',
            detail.content,
        )
        request_match = re.search(
            rb'name="request_id" value="([^"]+)"',
            detail.content,
        )
        self.assertIsNotNone(idempotency_match)
        self.assertIsNotNone(request_match)

        execute_url = reverse('proposal_execute', kwargs={'proposal_id': str(proposal.id)})
        response = self.client.post(
            execute_url,
            {
                'idempotency_key': idempotency_match.group(1).decode(),
                'request_id': request_match.group(1).decode(),
            },
        )
        self.assertEqual(response.status_code, 302)

        self.assertTrue(Customer.objects.filter(tenant=self.tenant, name='Beta').exists())
        proposal.refresh_from_db()
        self.assertEqual(proposal.status, Proposal.Status.EXECUTED)

    def test_chat_rename_prepares_proposal_without_changing_data(self):
        Customer.objects.create(tenant=self.tenant, name='Old Name')
        self.login()
        response = self.client.post(
            reverse('chat'),
            {'message': 'rename customer Old Name to New Name'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'proposal')
        self.assertTrue(
            Proposal.objects.filter(
                operation='customer.update',
                status=Proposal.Status.PENDING,
            ).exists()
        )
        self.assertEqual(Customer.objects.get(name='Old Name').name, 'Old Name')

    def test_chat_unsupported_message_falls_back(self):
        self.login()
        response = self.client.post(
            reverse('chat'),
            {'message': 'delete everything'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'I can help')
        self.assertEqual(Proposal.objects.count(), 0)

    def test_staff_cannot_prepare_customer_proposal(self):
        self.login('staff')
        response = self.client.post(
            reverse('customer_propose'),
            {'name': 'Staff Customer'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Access denied')
        self.assertEqual(Proposal.objects.count(), 0)