import uuid
from dataclasses import dataclass
from typing import Callable

from django.db import IntegrityError

from core.access import Permission, Principal, Role, TenantContext
from core.equipment import create_equipment, delete_equipment, update_equipment
from core.models import Customer
from core.modules import activate_module


@dataclass(frozen=True)
class OperationSpec:
    name: str
    permission: Permission
    approver_role: Role
    handler: Callable[[dict, Principal, TenantContext], dict]
    target_type: str
    version: int = 1
    module_key: str | None = None


def _text_field(payload: dict, field: str, max_length: int) -> str:
    value = payload.get(field)
    if not isinstance(value, str):
        raise ValueError(f'{field} must be text')
    value = value.strip()
    if not value or len(value) > max_length:
        raise ValueError(f'{field} must be between 1 and {max_length} characters')
    return value


def create_customer(
    payload: dict,
    principal: Principal,
    context: TenantContext,
) -> dict:
    name = _text_field(payload, 'name', 160)
    try:
        customer = Customer.objects.create(tenant_id=context.tenant_id, name=name)
    except IntegrityError:
        raise ValueError('Customer already exists') from None
    return {'customer_id': str(customer.id), 'name': customer.name}


def _uuid_field(payload: dict, field: str) -> str:
    value = payload.get(field)
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError):
        raise ValueError(f'{field} must be a UUID') from None


def update_customer(
    payload: dict,
    principal: Principal,
    context: TenantContext,
) -> dict:
    customer_id = _uuid_field(payload, 'customer_id')
    name = _text_field(payload, 'name', 160)
    try:
        customer = Customer.objects.get(id=customer_id, tenant_id=context.tenant_id)
    except Customer.DoesNotExist:
        raise ValueError('Customer not found') from None
    customer.name = name
    try:
        customer.save()
    except IntegrityError:
        raise ValueError('Customer already exists') from None
    return {'customer_id': str(customer.id), 'name': customer.name}


OPERATIONS: dict[str, OperationSpec] = {
    'customer.create': OperationSpec(
        name='customer.create',
        permission=Permission.CUSTOMER_WRITE,
        approver_role=Role.OWNER,
        handler=create_customer,
        target_type='customer',
        module_key='customer',
    ),
    'customer.update': OperationSpec(
        name='customer.update',
        permission=Permission.CUSTOMER_WRITE,
        approver_role=Role.MANAGER,
        handler=update_customer,
        target_type='customer',
        module_key='customer',
    ),
    'module.activate': OperationSpec(
        name='module.activate',
        permission=Permission.MODULE_ACTIVATE,
        approver_role=Role.OWNER,
        handler=activate_module,
        target_type='module',
    ),
    'equipment.create': OperationSpec(
        name='equipment.create',
        permission=Permission.EQUIPMENT_WRITE,
        approver_role=Role.OWNER,
        handler=create_equipment,
        target_type='equipment',
        module_key='equipment',
    ),
    'equipment.update': OperationSpec(
        name='equipment.update',
        permission=Permission.EQUIPMENT_WRITE,
        approver_role=Role.MANAGER,
        handler=update_equipment,
        target_type='equipment',
        module_key='equipment',
    ),
    'equipment.delete': OperationSpec(
        name='equipment.delete',
        permission=Permission.EQUIPMENT_WRITE,
        approver_role=Role.OWNER,
        handler=delete_equipment,
        target_type='equipment',
        module_key='equipment',
    ),
}


def get_operation(name: str) -> OperationSpec:
    try:
        return OPERATIONS[name]
    except KeyError:
        raise ValueError(f'Unknown operation: {name}') from None