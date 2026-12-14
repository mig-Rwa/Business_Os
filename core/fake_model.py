from dataclasses import dataclass


@dataclass(frozen=True)
class ChatIntent:
    action: str
    name: str | None = None
    old_name: str | None = None
    new_name: str | None = None


class FakeModelAdapter:
    """Deterministic stand-in for a model adapter.

    This is test transport, not a claim about a provider. It returns a narrow
    structured intent; the backend still validates and authorizes everything.
    """

    def parse(self, text: str) -> ChatIntent | None:
        if not isinstance(text, str):
            return None
        value = text.strip()
        lowered = value.lower()

        if lowered in {'list customers', 'show customers', 'customer list'}:
            return ChatIntent(action='list_customers')
        if lowered in {'help', 'what can you do'}:
            return ChatIntent(action='help')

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