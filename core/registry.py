from core.access import AccessDenied, Principal, TenantContext
from core.operations import OPERATIONS
from core.services import require_permission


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
                'approver_role': spec.approver_role.value,
            }
        )
    return capabilities