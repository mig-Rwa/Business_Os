from dataclasses import dataclass
from enum import StrEnum
from typing import Protocol


class Role(StrEnum):
    OWNER = "owner"
    MANAGER = "manager"
    STAFF = "staff"


class Permission(StrEnum):
    CUSTOMER_READ = "customer.read"
    CUSTOMER_WRITE = "customer.write"
    EQUIPMENT_READ = "equipment.read"
    EQUIPMENT_WRITE = "equipment.write"
    MODULE_DRAFT = "module.draft"
    MODULE_ACTIVATE = "module.activate"
    AUDIT_READ = "audit.read"


@dataclass(frozen=True, slots=True)
class Membership:
    id: str
    user_id: str
    tenant_id: str
    role: Role | str
    is_active: bool


@dataclass(frozen=True, slots=True)
class Principal:
    """Authenticated request principal; never derived from client-supplied context."""

    pk: str


@dataclass(frozen=True, slots=True)
class TenantContext:
    """Server-resolved identity scope, not an authorization grant."""

    user_id: str
    tenant_id: str
    membership_id: str


class MembershipReader(Protocol):
    def __call__(self, user_id: str, tenant_id: str) -> Membership | None: ...


class AccessDenied(PermissionError):
    """Generic denial message avoids disclosing tenant or membership details."""

    def __init__(self) -> None:
        super().__init__("Access denied")


_ROLE_PERMISSIONS: dict[Role, frozenset[Permission]] = {
    Role.OWNER: frozenset(Permission),
    Role.MANAGER: frozenset(
        {
            Permission.CUSTOMER_READ,
            Permission.CUSTOMER_WRITE,
            Permission.EQUIPMENT_READ,
            Permission.EQUIPMENT_WRITE,
            Permission.MODULE_DRAFT,
        }
    ),
    Role.STAFF: frozenset(),
}


def _active_membership(
    user_id: str,
    tenant_id: str,
    membership_reader: MembershipReader,
) -> Membership:
    membership = membership_reader(user_id, tenant_id)
    if (
        membership is None
        or not membership.is_active
        or membership.user_id != user_id
        or membership.tenant_id != tenant_id
        or not membership.id
    ):
        raise AccessDenied()
    return membership


def resolve_tenant_context(
    principal: Principal,
    selected_tenant_id: str | None,
    membership_reader: MembershipReader,
) -> TenantContext:
    """Resolve a requested tenant only after checking the authenticated membership."""
    if principal is None or not principal.pk or not selected_tenant_id:
        raise AccessDenied()

    membership = _active_membership(
        principal.pk,
        selected_tenant_id,
        membership_reader,
    )
    return TenantContext(
        user_id=membership.user_id,
        tenant_id=membership.tenant_id,
        membership_id=membership.id,
    )


def authorize(
    principal: Principal,
    context: TenantContext,
    permission: Permission | str,
    membership_reader: MembershipReader,
) -> None:
    """Bind the caller to a server-resolved context and re-read membership."""
    if not isinstance(context, TenantContext):
        raise AccessDenied()
    if principal is None or not principal.pk or principal.pk != context.user_id:
        raise AccessDenied()

    membership = _active_membership(context.user_id, context.tenant_id, membership_reader)
    if membership.id != context.membership_id:
        raise AccessDenied()

    try:
        required = Permission(permission)
        role = Role(membership.role)
    except (TypeError, ValueError):
        raise AccessDenied() from None

    if required not in _ROLE_PERMISSIONS.get(role, frozenset()):
        raise AccessDenied()


def require_role(
    principal: Principal,
    context: TenantContext,
    role: Role,
    membership_reader: MembershipReader,
) -> None:
    """Require an active membership with the exact role and a bound principal."""
    if not isinstance(context, TenantContext):
        raise AccessDenied()
    if principal is None or not principal.pk or principal.pk != context.user_id:
        raise AccessDenied()

    membership = _active_membership(context.user_id, context.tenant_id, membership_reader)
    if membership.id != context.membership_id:
        raise AccessDenied()
    try:
        membership_role = Role(membership.role)
    except (TypeError, ValueError):
        raise AccessDenied() from None
    if membership_role != role:
        raise AccessDenied()
