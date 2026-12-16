from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.fake_model import (
    ChatIntent,
    FakeModelAdapter,
    MalformedModelOutputError,
    ModelUnavailableError,
)
from core.models import Customer, Membership, Proposal, Tenant


class FakeModelFailureTests(TestCase):
    def setUp(self):
        self.password = 'test-password-123'
        self.tenant = Tenant.objects.create(name='Tenant A')
        self.owner = get_user_model().objects.create_user(
            username='owner',
            password=self.password,
        )
        Membership.objects.create(
            tenant=self.tenant,
            user=self.owner,
            role=Membership.Role.OWNER,
        )

    def login(self):
        self.assertTrue(
            self.client.login(username='owner', password=self.password)
        )

    def test_adapter_fail_and_malformed_modes_raise(self):
        with self.assertRaises(ModelUnavailableError):
            FakeModelAdapter(mode='fail').parse('help')

        with self.assertRaises(MalformedModelOutputError):
            FakeModelAdapter(mode='malformed').parse('help')

    def test_normal_mode_still_returns_structured_intent(self):
        intent = FakeModelAdapter(mode='normal').parse('help')

        self.assertIsInstance(intent, ChatIntent)
        self.assertEqual(intent.action, 'help')

    def test_invalid_mode_is_rejected(self):
        with self.assertRaises(ValueError):
            FakeModelAdapter(mode='unknown')

    @override_settings(FAKE_MODEL_MODE='fail')
    def test_chat_fails_closed_when_model_is_unavailable(self):
        self.login()
        response = self.client.post(
            reverse('chat'),
            {'message': 'create customer Should Not Exist'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'model is unavailable')
        self.assertContains(response, 'manual dashboards')
        self.assertEqual(Proposal.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    @override_settings(FAKE_MODEL_MODE='malformed')
    def test_chat_fails_closed_on_malformed_model_output(self):
        self.login()
        response = self.client.post(
            reverse('chat'),
            {'message': 'create customer Should Not Exist'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'malformed output')
        self.assertEqual(Proposal.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    def test_chat_fails_closed_when_adapter_returns_non_intent(self):
        class BadAdapter:
            def parse(self, text):
                return object()

        self.login()
        with patch('core.views.get_model_adapter', return_value=BadAdapter()):
            response = self.client.post(
                reverse('chat'),
                {'message': 'create customer Should Not Exist'},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'model is unavailable')
        self.assertEqual(Proposal.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)

    def test_manual_dashboard_works_while_model_is_down(self):
        self.login()
        Customer.objects.create(tenant=self.tenant, name='Manual Customer')

        with override_settings(FAKE_MODEL_MODE='fail'):
            response = self.client.get(reverse('customer_list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Manual Customer')