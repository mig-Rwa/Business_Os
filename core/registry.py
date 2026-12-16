from core.access import AccessDenied, Principal, TenantContext
from core.models import ModuleDefinition
from core.operations import OPERATIONS
from core.services import require_permission


def _active_module_keys(context: TenantContext) -> set[str]:
    return set(
        ModuleDefinition.objects.filter(
            tenant_id=context.tenant_id,
            status=ModuleDefinition.Status.ACTIVE,
        ).values_list('key', flat=True)
    )


def list_operations(
    principal: Principal,
    context: TenantContext,
) -> list[dict]:
    """Return only capabilities the caller may currently propose."""
    capabilities = []
    for name in sorted(OPERATIONS):
        spec = OPERATIONS[name]
        try:
            require_permission(principal, context, spec.permission)
        except AccessDenied:
            continue
        capabilities.append(
            {
                'capability_id': name,
                'operation': name,
                'version': spec.version,
                'target_type': spec.target_type,
                'module_key': spec.module_key,
                'approver_role': spec.approver_role.value,
            }
        )
    return capabilities


def list_available_operations(
    principal: Principal,
    context: TenantContext,
) -> list[dict]:
    """Return authorized capabilities for active modules only."""
    active = _active_module_keys(context)
    return [
        item
        for item in list_operations(principal, context)
        if item['module_key'] is None or item['module_key'] in active
    ]