import hashlib
import json
import re
import uuid

from django.db import transaction
from django.utils import timezone

from core.access import Permission, Principal, TenantContext
from core.models import AuditEvent, ModuleDefinition, ModuleDefinitionVersion
from core.services import record_audit_event, require_permission


_MODULE_KEY = re.compile(r'[a-z][a-z0-9_]{1,49}\Z')
_FIELD_KEY = re.compile(r'[a-z][a-z0-9_]{1,49}\Z')
_FIELD_TYPES = {'string', 'integer', 'decimal', 'boolean', 'date', 'enum', 'reference'}
_ROLES = {'owner', 'manager', 'staff'}
_TOP_LEVEL_KEYS = {'key', 'label', 'schema_version', 'fields', 'views', 'access'}
_FIELD_KEYS = {
    'key',
    'type',
    'required',
    'max_length',
    'unique',
    'options',
    'target',
}


def _canonical_json(value) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
    )


def _definition_hash(definition: dict) -> str:
    return hashlib.sha256(_canonical_json(definition).encode('utf-8')).hexdigest()


def _require_bool(value: object, field: str) -> bool:
    if not isinstance(value, bool):
        raise ValueError(f'{field} must be true or false')
    return value


def _validate_definition(definition: object) -> dict:
    if not isinstance(definition, dict):
        raise ValueError('Definition must be an object')

    unknown = set(definition) - _TOP_LEVEL_KEYS
    if unknown:
        raise ValueError(f'Unsupported definition keys: {", ".join(sorted(unknown))}')

    key = definition.get('key')
    label = definition.get('label')
    schema_version = definition.get('schema_version')

    if not isinstance(key, str) or not _MODULE_KEY.fullmatch(key):
        raise ValueError('Module key must start with a lowercase letter and use [a-z0-9_]')
    if not isinstance(label, str) or not 1 <= len(label) <= 120:
        raise ValueError('Label must be 1-120 characters')
    if schema_version != 1:
        raise ValueError('Only schema version 1 is supported')

    fields = definition.get('fields')
    if not isinstance(fields, list) or not 1 <= len(fields) <= 50:
        raise ValueError('fields must be a list of 1-50 field definitions')

    normalized_fields = []
    seen_field_keys = set()
    for raw_field in fields:
        if not isinstance(raw_field, dict):
            raise ValueError('Each field must be an object')

        unknown = set(raw_field) - _FIELD_KEYS
        if unknown:
            raise ValueError(f'Unsupported field keys: {", ".join(sorted(unknown))}')

        field_key = raw_field.get('key')
        field_type = raw_field.get('type')
        if not isinstance(field_key, str) or not _FIELD_KEY.fullmatch(field_key):
            raise ValueError('Field key must start with a lowercase letter and use [a-z0-9_]')
        if field_key in seen_field_keys:
            raise ValueError(f'Duplicate field key: {field_key}')
        if field_type not in _FIELD_TYPES:
            raise ValueError(f'Unsupported field type: {field_type}')

        required = _require_bool(raw_field.get('required', False), 'required')
        normalized = {
            'key': field_key,
            'type': field_type,
            'required': required,
        }

        if field_type == 'string':
            max_length = raw_field.get('max_length')
            if not isinstance(max_length, int) or isinstance(max_length, bool):
                raise ValueError('string field requires an integer max_length')
            if not 1 <= max_length <= 255:
                raise ValueError('string max_length must be 1-255')
            normalized['max_length'] = max_length

            if 'unique' in raw_field:
                normalized['unique'] = _require_bool(raw_field['unique'], 'unique')

        elif field_type == 'enum':
            options = raw_field.get('options')
            if not isinstance(options, list) or not 1 <= len(options) <= 100:
                raise ValueError('enum options must be a list of 1-100 values')
            clean_options = []
            for option in options:
                if not isinstance(option, str) or not 1 <= len(option) <= 80:
                    raise ValueError('enum option must be 1-80 characters')
                clean_options.append(option)
            if len(set(clean_options)) != len(clean_options):
                raise ValueError('enum options must be unique')
            normalized['options'] = clean_options

        elif field_type == 'reference':
            target = raw_field.get('target')
            if target != 'native.customer':
                raise ValueError("Only native.customer references are supported")
            normalized['target'] = target

        normalized_fields.append(normalized)
        seen_field_keys.add(field_key)

    views = definition.get('views', {})
    if views is None:
        views = {}
    if not isinstance(views, dict) or set(views) - {'list'}:
        raise ValueError('views only supports the list key')
    list_fields = views.get('list')
    if list_fields is not None:
        if not isinstance(list_fields, list) or not 1 <= len(list_fields) <= 50:
            raise ValueError('views.list must be a list of 1-50 field keys')
        for field_key in list_fields:
            if not isinstance(field_key, str) or field_key not in seen_field_keys:
                raise ValueError(f'views.list contains unknown field: {field_key}')
        views = {'list': list_fields}
    else:
        views = {}

    access = definition.get('access', {})
    if access is None:
        access = {}
    if not isinstance(access, dict) or set(access) - {'read', 'create', 'update'}:
        raise ValueError('access only supports read, create and update')
    normalized_access = {}
    for action in ('read', 'create', 'update'):
        roles = access.get(action)
        if roles is None:
            continue
        if not isinstance(roles, list):
            raise ValueError(f'access.{action} must be a list of roles')
        clean_roles = []
        for role in roles:
            if role not in _ROLES:
                raise ValueError(f'Unsupported access role: {role}')
            if role not in clean_roles:
                clean_roles.append(role)
        normalized_access[action] = clean_roles

    return {
        'key': key,
        'label': label,
        'schema_version': 1,
        'fields': normalized_fields,
        'views': views,
        'access': normalized_access,
    }


def _parse_definition_id(payload: dict) -> uuid.UUID:
    try:
        return uuid.UUID(str(payload.get('definition_id')))
    except (TypeError, ValueError, AttributeError):
        raise ValueError('definition_id must be a UUID') from None


def create_module_draft(
    principal: Principal,
    context: TenantContext,
    definition: object,
) -> ModuleDefinition:
    """Validate and store a declarative module draft; activation stays approval-gated."""
    require_permission(principal, context, Permission.MODULE_DRAFT)

    normalized = _validate_definition(definition)
    if ModuleDefinition.objects.filter(
        tenant_id=context.tenant_id,
        key=normalized['key'],
    ).exists():
        raise ValueError('Module key already exists for this tenant')

    with transaction.atomic():
        module = ModuleDefinition.objects.create(
            tenant_id=context.tenant_id,
            key=normalized['key'],
            label=normalized['label'],
            schema_version=1,
            definition=normalized,
            definition_hash=_definition_hash(normalized),
            status=ModuleDefinition.Status.DRAFT,
            created_by_id=context.membership_id,
        )
        ModuleDefinitionVersion.objects.create(
            module=module,
            version=1,
            definition=normalized,
            definition_hash=module.definition_hash,
            created_by_id=context.membership_id,
        )
        record_audit_event(
            principal,
            context,
            request_id=uuid.uuid4(),
            channel=AuditEvent.Channel.WEB,
            operation='module.draft',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
            resource_type='module_definition',
            resource_id=str(module.id),
        )
    return module


def preview_module_draft(
    principal: Principal,
    context: TenantContext,
    definition_id: object,
) -> dict:
    require_permission(principal, context, Permission.MODULE_DRAFT)
    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        raise ValueError('Module draft not found') from None

    fields = module.definition.get('fields', [])
    versions = list(
        module.versions.order_by('version').values(
            'version',
            'definition_hash',
            'created_at',
        )
    )
    return {
        'id': str(module.id),
        'key': module.key,
        'label': module.label,
        'status': module.status,
        'schema_version': module.schema_version,
        'definition_hash': module.definition_hash,
        'field_count': len(fields),
        'required_fields': [field['key'] for field in fields if field['required']],
        'views': module.definition.get('views', {}),
        'access': module.definition.get('access', {}),
        'version_count': len(versions),
        'versions': versions,
    }


def update_module_draft(
    principal: Principal,
    context: TenantContext,
    definition_id: object,
    definition: object,
) -> ModuleDefinition:
    """Replace a draft definition and recompute its hash; active modules are immutable."""
    require_permission(principal, context, Permission.MODULE_DRAFT)
    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        raise ValueError('Module draft not found') from None

    if module.status != ModuleDefinition.Status.DRAFT:
        raise ValueError('Active modules cannot be edited')

    normalized = _validate_definition(definition)
    if normalized['key'] != module.key:
        raise ValueError('Module key cannot be changed')

    with transaction.atomic():
        previous_version = (
            module.versions.order_by('-version').first()
        )
        next_version = (
            previous_version.version + 1 if previous_version else 1
        )
        module.label = normalized['label']
        module.definition = normalized
        module.definition_hash = _definition_hash(normalized)
        module.save()
        ModuleDefinitionVersion.objects.create(
            module=module,
            version=next_version,
            definition=normalized,
            definition_hash=module.definition_hash,
            created_by_id=context.membership_id,
        )
        record_audit_event(
            principal,
            context,
            request_id=uuid.uuid4(),
            channel=AuditEvent.Channel.WEB,
            operation='module.draft.update',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
            resource_type='module_definition',
            resource_id=str(module.id),
        )
    return module


def delete_module_draft(
    principal: Principal,
    context: TenantContext,
    definition_id: object,
) -> dict:
    """Delete a draft module after audit; active/retired modules are immutable."""
    require_permission(principal, context, Permission.MODULE_DRAFT)
    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        raise ValueError('Module draft not found') from None

    if module.status != ModuleDefinition.Status.DRAFT:
        raise ValueError('Only drafts can be deleted')

    module_id = str(module.id)
    with transaction.atomic():
        module.delete()
        record_audit_event(
            principal,
            context,
            request_id=uuid.uuid4(),
            channel=AuditEvent.Channel.WEB,
            operation='module.draft.delete',
            decision=AuditEvent.Decision.ALLOW,
            outcome=AuditEvent.Outcome.SUCCEEDED,
            resource_type='module_definition',
            resource_id=module_id,
        )
    return {'module_id': module_id}


def activate_module(payload: dict, principal: Principal, context: TenantContext) -> dict:
    """Execution handler for the approval-gated module.activate operation."""
    definition_id = _parse_definition_id(payload)
    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        raise ValueError('Module draft not found') from None

    if module.status != ModuleDefinition.Status.DRAFT:
        raise ValueError('Module draft is not activatable')
    if _definition_hash(module.definition) != module.definition_hash:
        raise ValueError('Module definition hash mismatch')
    if ModuleDefinition.objects.filter(
        tenant_id=context.tenant_id,
        key=module.key,
        status=ModuleDefinition.Status.ACTIVE,
    ).exclude(pk=module.pk).exists():
        raise ValueError('Another active module uses this key')

    module.status = ModuleDefinition.Status.ACTIVE
    module.activated_at = timezone.now()
    module.save()

    return {
        'module_id': str(module.id),
        'key': module.key,
        'label': module.label,
        'status': module.status,
    }