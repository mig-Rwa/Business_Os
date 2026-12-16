import re
from dataclasses import dataclass


class ModelAdapterError(Exception):
    pass


class ModelUnavailableError(ModelAdapterError):
    pass


class MalformedModelOutputError(ModelAdapterError):
    pass


@dataclass(frozen=True)
class ChatIntent:
    action: str
    name: str | None = None
    old_name: str | None = None
    new_name: str | None = None
    serial: str | None = None
    status: str | None = None
    next_service: str | None = None
    customer: str | None = None


class FakeModelAdapter:
    """Deterministic stand-in for a model adapter.

    This is test transport, not a claim about a provider. It returns a narrow
    structured intent; the backend still validates and authorizes everything.
    ``fail`` and ``malformed`` modes simulate adapter outages and bad output.
    """

    def __init__(self, mode: str = 'normal') -> None:
        if mode not in {'normal', 'fail', 'malformed'}:
            raise ValueError('Unknown fake model mode')
        self.mode = mode

    def parse(self, text: str) -> ChatIntent | None:
        if self.mode == 'fail':
            raise ModelUnavailableError('Model unavailable')
        if self.mode == 'malformed':
            raise MalformedModelOutputError('Malformed model output')
        if not isinstance(text, str):
            return None
        value = text.strip()
        lowered = value.lower()

        if lowered in {'list customers', 'show customers', 'customer list'}:
            return ChatIntent(action='list_customers')
        if lowered in {'list equipment', 'show equipment', 'equipment list'}:
            return ChatIntent(action='list_equipment')
        if lowered in {'equipment counts', 'counts by status', 'equipment count'}:
            return ChatIntent(action='equipment_counts')
        if lowered in {'list capabilities', 'show capabilities', 'capabilities'}:
            return ChatIntent(action='list_capabilities')
        if lowered in {'help', 'what can you do'}:
            return ChatIntent(action='help')

        equipment_patterns = (
            'create equipment ',
            'add equipment ',
            'new equipment ',
        )
        for prefix in equipment_patterns:
            if lowered.startswith(prefix):
                remainder = value[len(prefix):].strip(' .')
                match = re.fullmatch(
                    r'(?P<name>.+?)\s+serial\s+(?P<serial>\S+)'
                    r'(?:\s+status\s+(?P<status>\S+))?'
                    r'(?:\s+next\s+service\s+(?P<next_service>\d{4}-\d{2}-\d{2}))?'
                    r'(?:\s+customer\s+(?P<customer>.+))?',
                    remainder,
                    re.IGNORECASE,
                )
                if match:
                    return ChatIntent(
                        action='create_equipment',
                        name=match.group('name').strip(' .'),
                        serial=match.group('serial').strip(' .'),
                        status=match.group('status'),
                        next_service=match.group('next_service'),
                        customer=match.group('customer').strip(' .') if match.group('customer') else None,
                    )

        create_patterns = (
            'create customer ',
            'add customer ',
            'new customer ',
        )
        for prefix in create_patterns:
            if lowered.startswith(prefix):
                name = value[len(prefix):].strip(' .')
                if name:
                    return ChatIntent(action='create_customer', name=name)

        rename_patterns = (
            'rename customer ',
            'change customer ',
        )
        for prefix in rename_patterns:
            if lowered.startswith(prefix):
                remainder = value[len(prefix):].strip()
                if ' to ' in remainder:
                    old_name, new_name = remainder.split(' to ', 1)
                    old_name = old_name.strip(' .')
                    new_name = new_name.strip(' .')
                    if old_name and new_name:
                        return ChatIntent(
                            action='rename_customer',
                            old_name=old_name,
                            new_name=new_name,
                        )
        return None