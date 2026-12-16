import uuid
from datetime import date
from decimal import Decimal, InvalidOperation

from django.db import IntegrityError
from django.db.models import Count

from core.access import Permission, Principal, TenantContext
from core.models import Customer, Equipment, ModuleDefinition
from core.services import require_permission


EQUIPMENT_MODULE_KEY = 'equipment'
_REQUIRED_FIELD_KEYS = {'name', 'serial', 'status', 'next_service', 'customer'}


def _active_module(context: TenantContext) -> ModuleDefinition:
    try:
        return ModuleDefinition.objects.get(
            tenant_id=context.tenant_id,
            key=EQUIPMENT_MODULE_KEY,
            status=ModuleDefinition.Status.ACTIVE,
        )
    except ModuleDefinition.DoesNotExist:
        raise ValueError('Active equipment module not found') from None


def _field_map(module: ModuleDefinition) -> dict[str, dict]:
    fields = module.definition.get('fields', [])
    mapping = {field['key']: field for field in fields}
    missing = _REQUIRED_FIELD_KEYS - mapping.keys()
    if missing:
        raise ValueError(
            'Active equipment module is missing required fields: '
            + ', '.join(sorted(missing))
        )
    unsupported = set(mapping) - _REQUIRED_FIELD_KEYS
    if unsupported:
        raise ValueError(
            'Active equipment module has unsupported fields: '
            + ', '.join(sorted(unsupported))
        )
    return mapping


def _default_for(field: dict) -> object:
    field_type = field['type']
    if field_type == 'string':
        return ''
    if field_type == 'boolean':
        return False
    return None


def _coerce_field(
    field: dict,
    value: object,
    context: TenantContext,
    *,
    exclude_equipment_id: object = None,
) -> object:
    field_type = field['type']
    field_key = field['key']

    if value is None:
        if field.get('required'):
            raise ValueError(f'Missing required field: {field_key}')
        return _default_for(field)

    if field_type == 'string':
        if not isinstance(value, str):
            raise ValueError(f'{field_key} must be text')
        value = value.strip()
        if not value and field.get('required'):
            raise ValueError(f'{field_key} must not be empty')
        max_length = field.get('max_length')
        if max_length is not None and len(value) > max_length:
            raise ValueError(f'{field_key} must be at most {max_length} characters')
        if field.get('unique') and field_key == 'serial':
            serial_query = Equipment.objects.filter(
                tenant_id=context.tenant_id,
                serial=value,
            )
            if exclude_equipment_id is not None:
                serial_query = serial_query.exclude(pk=exclude_equipment_id)
            if serial_query.exists():
                raise ValueError('Equipment serial already exists')
        return value

    if field_type == 'integer':
        if isinstance(value, bool) or not isinstance(value, (int, str)):
            raise ValueError(f'{field_key} must be an integer')
        try:
            return int(value)
        except ValueError:
            raise ValueError(f'{field_key} must be an integer') from None

    if field_type == 'decimal':
        if isinstance(value, bool) or not isinstance(value, (str, int, float, Decimal)):
            raise ValueError(f'{field_key} must be a number')
        try:
            number = Decimal(str(value))
        except InvalidOperation:
            raise ValueError(f'{field_key} must be a number') from None
        if not number.is_finite():
            raise ValueError(f'{field_key} must be a finite number')
        return number

    if field_type == 'boolean':
        if not isinstance(value, bool):
            raise ValueError(f'{field_key} must be true or false')
        return value

    if field_type == 'date':
        if not isinstance(value, str):
            raise ValueError(f'{field_key} must be a date in YYYY-MM-DD format')
        try:
            return date.fromisoformat(value.strip())
        except ValueError:
            raise ValueError(
                f'{field_key} must be a valid date in YYYY-MM-DD format'
            ) from None

    if field_type == 'enum':
        if not isinstance(value, str):
            raise ValueError(f'{field_key} must be text')
        options = field.get('options', [])
        if value not in options:
            raise ValueError(
                f"{field_key} must be one of: {', '.join(options)}"
            )
        return value

    if field_type == 'reference':
        if not isinstance(value, str):
            raise ValueError(f'{field_key} must be a customer reference')
        try:
            customer_id = str(uuid.UUID(value.strip()))
        except ValueError:
            customer_id = None
        if customer_id is not None:
            customer = Customer.objects.filter(
                id=customer_id,
                tenant_id=context.tenant_id,
            ).first()
        else:
            customer = Customer.objects.filter(
                tenant_id=context.tenant_id,
                name__iexact=value.strip(),
            ).first()
        if customer is None:
            raise ValueError(f'Reference customer not found in this tenant: {field_key}')
        return customer

    raise ValueError(f'Unsupported field type: {field_type}')


def _validate_payload(
    module: ModuleDefinition,
    payload: object,
    context: TenantContext,
) -> dict[str, object]:
    if not isinstance(payload, dict):
        raise ValueError('Payload must be an object')
    mapping = _field_map(module)
    unknown = set(payload) - mapping.keys()
    if unknown:
        raise ValueError(f'Unsupported equipment fields: {", ".join(sorted(unknown))}')
    return {
        key: _coerce_field(field, payload.get(key), context)
        for key, field in mapping.items()
    }


def validate_equipment_payload(
    principal: Principal,
    context: TenantContext,
    payload: object,
) -> dict[str, object]:
    require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    module = _active_module(context)
    return _validate_payload(module, payload, context)


def create_equipment(
    payload: dict,
    principal: Principal,
    context: TenantContext,
) -> dict:
    require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    module = _active_module(context)
    values = _validate_payload(module, payload, context)

    try:
        equipment = Equipment.objects.create(
            tenant_id=context.tenant_id,
            module_definition=module,
            name=values['name'],
            serial=values['serial'],
            status=values.get('status') or Equipment.Status.AVAILABLE,
            next_service_date=values.get('next_service'),
            customer=values.get('customer'),
            created_by_id=context.membership_id,
        )
    except IntegrityError:
        raise ValueError('Equipment serial already exists') from None

    return {
        'equipment_id': str(equipment.id),
        'name': equipment.name,
        'serial': equipment.serial,
        'status': equipment.status,
    }


def _equipment_existing_values(
    equipment: Equipment,
    mapping: dict[str, dict],
) -> dict[str, object]:
    values = {}
    for key in mapping:
        if key == 'name':
            values[key] = equipment.name
        elif key == 'serial':
            values[key] = equipment.serial
        elif key == 'status':
            values[key] = equipment.status
        elif key == 'next_service':
            values[key] = (
                equipment.next_service_date.isoformat()
                if equipment.next_service_date
                else None
            )
        elif key == 'customer':
            values[key] = str(equipment.customer_id) if equipment.customer_id else None
        else:
            values[key] = None
    return values


def update_equipment(
    payload: dict,
    principal: Principal,
    context: TenantContext,
) -> dict:
    require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    module = _active_module(context)
    mapping = _field_map(module)

    try:
        equipment_id = str(uuid.UUID(str(payload.get('equipment_id'))))
    except (TypeError, ValueError):
        raise ValueError('equipment_id must be a UUID') from None

    try:
        equipment = Equipment.objects.get(
            id=equipment_id,
            tenant_id=context.tenant_id,
        )
    except Equipment.DoesNotExist:
        raise ValueError('Equipment not found') from None

    provided = set(payload) - {'equipment_id'}
    unknown = provided - mapping.keys()
    if unknown:
        raise ValueError(f'Unsupported equipment fields: {", ".join(sorted(unknown))}')
    if not provided:
        raise ValueError('No equipment fields provided')

    existing = _equipment_existing_values(equipment, mapping)
    values = {}
    for key, field in mapping.items():
        if key in provided:
            values[key] = _coerce_field(
                field,
                payload[key],
                context,
                exclude_equipment_id=equipment.id,
            )
        else:
            values[key] = _coerce_field(field, existing[key], context)

    model_fields = {
        'name': 'name',
        'serial': 'serial',
        'status': 'status',
        'next_service': 'next_service_date',
        'customer': 'customer',
    }
    updates = [(model_fields[key], values[key]) for key in provided]
    try:
        for field, value in updates:
            setattr(equipment, field, value)
        equipment.save(
            update_fields=[field for field, _ in updates] + ['updated_at']
        )
    except IntegrityError:
        raise ValueError('Equipment serial already exists') from None

    return {
        'equipment_id': str(equipment.id),
        'name': equipment.name,
        'serial': equipment.serial,
        'status': equipment.status,
    }


def validate_equipment_update_payload(
    principal: Principal,
    context: TenantContext,
    equipment_id: object,
    payload: object,
) -> bool:
    require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    module = _active_module(context)
    mapping = _field_map(module)

    try:
        equipment_id_value = str(uuid.UUID(str(equipment_id)))
    except (TypeError, ValueError):
        raise ValueError('equipment_id must be a UUID') from None

    try:
        equipment = Equipment.objects.get(
            id=equipment_id_value,
            tenant_id=context.tenant_id,
        )
    except Equipment.DoesNotExist:
        raise ValueError('Equipment not found') from None

    if not isinstance(payload, dict):
        raise ValueError('Payload must be an object')
    provided = set(payload) - {'equipment_id'}
    unknown = provided - mapping.keys()
    if unknown:
        raise ValueError(f'Unsupported equipment fields: {", ".join(sorted(unknown))}')
    if not provided:
        raise ValueError('No equipment fields provided')

    for key in provided:
        _coerce_field(
            mapping[key],
            payload[key],
            context,
            exclude_equipment_id=equipment.id,
        )
    return True


def delete_equipment(
    payload: dict,
    principal: Principal,
    context: TenantContext,
) -> dict:
    require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    try:
        equipment_id = str(uuid.UUID(str(payload.get('equipment_id'))))
    except (TypeError, ValueError):
        raise ValueError('equipment_id must be a UUID') from None

    try:
        equipment = Equipment.objects.get(
            id=equipment_id,
            tenant_id=context.tenant_id,
        )
    except Equipment.DoesNotExist:
        raise ValueError('Equipment not found') from None

    equipment_id_str = str(equipment.id)
    equipment.delete()
    return {'equipment_id': equipment_id_str, 'status': 'deleted'}


def _iso_date(value: object) -> str | None:
    return value.isoformat() if value else None


def list_equipment(
    principal: Principal,
    context: TenantContext,
    *,
    status: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    require_permission(principal, context, Permission.EQUIPMENT_READ)

    queryset = Equipment.objects.filter(tenant_id=context.tenant_id).select_related(
        'customer'
    )
    if status is not None:
        if status not in Equipment.Status.values:
            raise ValueError(f'Unknown equipment status: {status}')
        queryset = queryset.filter(status=status)

    total = queryset.count()
    safe_limit = max(1, min(200, int(limit)))
    safe_offset = max(0, int(offset))
    items = [
        {
            'equipment_id': str(equipment.id),
            'name': equipment.name,
            'serial': equipment.serial,
            'status': equipment.status,
            'next_service_date': _iso_date(equipment.next_service_date),
            'customer_id': str(equipment.customer_id) if equipment.customer_id else None,
            'customer': equipment.customer.name if equipment.customer else None,
        }
        for equipment in queryset[
            safe_offset:safe_offset + safe_limit
        ]
    ]
    return {
        'items': items,
        'total': total,
        'limit': safe_limit,
        'offset': safe_offset,
    }


def equipment_counts(
    principal: Principal,
    context: TenantContext,
) -> dict:
    require_permission(principal, context, Permission.EQUIPMENT_READ)

    queryset = Equipment.objects.filter(tenant_id=context.tenant_id)
    by_status = {status: 0 for status in Equipment.Status.values}
    for row in queryset.values('status').annotate(total=Count('id')):
        by_status[row['status']] = row['total']
    return {
        'total': queryset.count(),
        'by_status': by_status,
    }