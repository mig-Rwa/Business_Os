import uuid

from core.access import Permission, Principal, TenantContext
from core.models import Customer
from core.services import require_permission


def _uuid(value, field: str) -> str:
    try:
        return str(uuid.UUID(str(value)))
    except (TypeError, ValueError):
        raise ValueError(f'{field} must be a UUID') from None


def _pagination(limit: int, offset: int) -> tuple[int, int]:
    if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError('limit must be between 1 and 200')
    if isinstance(offset, bool) or not isinstance(offset, int) or offset < 0:
        raise ValueError('offset must be non-negative')
    return limit, offset


def list_customers(
    principal: Principal,
    context: TenantContext,
    *,
    query: str | None = None,
    limit: int = 50,
    offset: int = 0,
) -> dict:
    require_permission(principal, context, Permission.CUSTOMER_READ)
    limit, offset = _pagination(limit, offset)

    customers = Customer.objects.filter(tenant_id=context.tenant_id)
    if query is not None:
        if not isinstance(query, str) or len(query) > 160:
            raise ValueError('query must be between 0 and 160 characters')
        stripped = query.strip()
        if stripped:
            customers = customers.filter(name__icontains=stripped)

    total = customers.count()
    rows = list(customers.order_by('name')[offset:offset + limit])
    return {
        'items': [
            {'customer_id': str(customer.id), 'name': customer.name}
            for customer in rows
        ],
        'total': total,
        'limit': limit,
        'offset': offset,
    }


def get_customer(
    principal: Principal,
    context: TenantContext,
    customer_id: str,
) -> dict:
    require_permission(principal, context, Permission.CUSTOMER_READ)
    try:
        customer = Customer.objects.get(
            id=_uuid(customer_id, 'customer_id'),
            tenant_id=context.tenant_id,
        )
    except Customer.DoesNotExist:
        raise ValueError('Customer not found') from None
    return {'customer_id': str(customer.id), 'name': customer.name}