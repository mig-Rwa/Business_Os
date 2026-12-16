import json
import urllib.error
import urllib.request
from typing import Protocol

from django.conf import settings

from core.fake_model import (
    ChatIntent,
    FakeModelAdapter,
    MalformedModelOutputError,
    ModelAdapterError,
    ModelUnavailableError,
)


KNOWN_ACTIONS = frozenset(
    {
        'list_customers',
        'list_equipment',
        'equipment_counts',
        'list_capabilities',
        'help',
        'create_equipment',
        'create_customer',
        'rename_customer',
    }
)


class ModelAdapter(Protocol):
    def parse(self, text: str) -> ChatIntent | None:
        ...


def _optional_string(payload: dict, key: str) -> str | None:
    value = payload.get(key)
    if value is None:
        return None
    if not isinstance(value, str):
        raise MalformedModelOutputError(f'Malformed model output: {key} must be text')
    return value


def _intent_from_payload(payload: object) -> ChatIntent:
    if not isinstance(payload, dict):
        raise MalformedModelOutputError('Malformed model output: expected object')
    action = payload.get('action')
    if not isinstance(action, str) or not action.strip():
        raise MalformedModelOutputError('Malformed model output: missing action')
    action = action.strip()
    if action not in KNOWN_ACTIONS:
        raise MalformedModelOutputError('Malformed model output: unknown action')
    return ChatIntent(
        action=action,
        name=_optional_string(payload, 'name'),
        old_name=_optional_string(payload, 'old_name'),
        new_name=_optional_string(payload, 'new_name'),
        serial=_optional_string(payload, 'serial'),
        status=_optional_string(payload, 'status'),
        next_service=_optional_string(payload, 'next_service'),
        customer=_optional_string(payload, 'customer'),
    )


class HttpModelAdapter:
    """Provider-independent HTTP adapter boundary.

    The provider is responsible for returning one narrow intent object. The
    backend still validates and authorizes the intent; this adapter only turns
    text into a structured model output and fails closed on bad output or
    transport errors.
    """

    def __init__(self, url: str, timeout: float = 5.0) -> None:
        if not url:
            raise ModelAdapterError('Model adapter URL is required')
        if timeout <= 0:
            raise ModelAdapterError('Model adapter timeout must be positive')
        self.url = url
        self.timeout = timeout

    def parse(self, text: str) -> ChatIntent | None:
        if not isinstance(text, str):
            raise MalformedModelOutputError('Malformed model output: message must be text')
        body = json.dumps({'message': text}).encode('utf-8')
        request = urllib.request.Request(
            self.url,
            data=body,
            headers={
                'Accept': 'application/json',
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                raw = response.read()
        except (urllib.error.URLError, TimeoutError, OSError) as exc:
            raise ModelUnavailableError('Model unavailable') from exc
        try:
            payload = json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as exc:
            raise MalformedModelOutputError('Malformed model output') from exc
        return _intent_from_payload(payload)


def get_model_adapter() -> ModelAdapter:
    name = getattr(settings, 'MODEL_ADAPTER', 'fake')
    if name == 'fake':
        return FakeModelAdapter(mode=getattr(settings, 'FAKE_MODEL_MODE', 'normal'))
    if name == 'http':
        url = getattr(settings, 'MODEL_ADAPTER_URL', '')
        if not url:
            raise ModelAdapterError('MODEL_ADAPTER_URL is not configured')
        timeout = getattr(settings, 'MODEL_ADAPTER_TIMEOUT', 5.0)
        return HttpModelAdapter(url, timeout=timeout)
    raise ModelAdapterError(f'Unknown model adapter: {name}')