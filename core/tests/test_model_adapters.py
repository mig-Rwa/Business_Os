import json
import urllib.error
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from core.fake_model import (
    MalformedModelOutputError,
    ModelAdapterError,
    ModelUnavailableError,
)
from core.models import Customer, Membership, Proposal, Tenant
from core.model_adapters import HttpModelAdapter, get_model_adapter


class FakeResponse:
    def __init__(self, body: bytes):
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def read(self):
        return self.body


class ModelAdapterTests(TestCase):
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

    def test_http_adapter_success_returns_structured_intent(self):
        body = json.dumps({'action': 'create_customer', 'name': 'Ada'}).encode()
        with patch(
            'core.model_adapters.urllib.request.urlopen',
            return_value=FakeResponse(body),
        ):
            intent = HttpModelAdapter('https://example.test/model').parse('anything')

        self.assertIsNotNone(intent)
        self.assertEqual(intent.action, 'create_customer')
        self.assertEqual(intent.name, 'Ada')

    def test_http_adapter_rejects_unknown_action(self):
        body = json.dumps({'action': 'delete_all'}).encode()
        with patch(
            'core.model_adapters.urllib.request.urlopen',
            return_value=FakeResponse(body),
        ):
            with self.assertRaises(MalformedModelOutputError):
                HttpModelAdapter('https://example.test/model').parse('anything')

    def test_http_adapter_rejects_bad_json(self):
        with patch(
            'core.model_adapters.urllib.request.urlopen',
            return_value=FakeResponse(b'not json'),
        ):
            with self.assertRaises(MalformedModelOutputError):
                HttpModelAdapter('https://example.test/model').parse('anything')

    def test_http_adapter_fails_closed_on_network_error(self):
        with patch(
            'core.model_adapters.urllib.request.urlopen',
            side_effect=urllib.error.URLError('unavailable'),
        ):
            with self.assertRaises(ModelUnavailableError):
                HttpModelAdapter('https://example.test/model').parse('anything')

    def test_factory_selects_http_adapter(self):
        with override_settings(
            MODEL_ADAPTER='http',
            MODEL_ADAPTER_URL='https://example.test/model',
            MODEL_ADAPTER_TIMEOUT=2,
        ):
            adapter = get_model_adapter()

        self.assertIsInstance(adapter, HttpModelAdapter)

    def test_factory_fails_closed_without_http_url(self):
        with override_settings(
            MODEL_ADAPTER='http',
            MODEL_ADAPTER_URL='',
            MODEL_ADAPTER_TIMEOUT=2,
        ):
            with self.assertRaises(ModelAdapterError):
                get_model_adapter()

    def test_factory_rejects_unknown_adapter(self):
        with override_settings(
            MODEL_ADAPTER='bogus',
            MODEL_ADAPTER_URL='',
            MODEL_ADAPTER_TIMEOUT=2,
        ):
            with self.assertRaises(ModelAdapterError):
                get_model_adapter()

    def test_chat_uses_http_adapter_and_prepares_proposal(self):
        body = json.dumps({'action': 'create_customer', 'name': 'Ada'}).encode()
        self.login()

        with override_settings(
            MODEL_ADAPTER='http',
            MODEL_ADAPTER_URL='https://example.test/model',
            MODEL_ADAPTER_TIMEOUT=2,
        ), patch(
            'core.model_adapters.urllib.request.urlopen',
            return_value=FakeResponse(body),
        ):
            response = self.client.post(
                reverse('chat'),
                {'message': 'create customer Ada'},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'proposal')
        self.assertEqual(Customer.objects.count(), 0)
        self.assertEqual(Proposal.objects.count(), 1)

    def test_chat_fails_closed_on_malformed_http_output(self):
        body = json.dumps({'action': 'delete_all'}).encode()
        self.login()

        with override_settings(
            MODEL_ADAPTER='http',
            MODEL_ADAPTER_URL='https://example.test/model',
            MODEL_ADAPTER_TIMEOUT=2,
        ), patch(
            'core.model_adapters.urllib.request.urlopen',
            return_value=FakeResponse(body),
        ):
            response = self.client.post(
                reverse('chat'),
                {'message': 'create customer Ada'},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'malformed output')
        self.assertEqual(Proposal.objects.count(), 0)
        self.assertEqual(Customer.objects.count(), 0)