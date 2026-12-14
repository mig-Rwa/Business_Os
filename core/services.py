import re
import uuid

from django.core.exceptions import ValidationError

from core.access import (
    AccessDenied,
    Membership as MembershipSnapshot,
    Permission,
    Principal,
    TenantContext,
    authorize,
    resolve_tenant_context,
)
from core.models import AuditEvent, Membership as MembershipModel


_OPERATION_NAME = re.compile(r'[a-z0-9][a-z0-9_.:-]{0,119}\Z')
_RESOURCE_TYPE = re.compile(r'[a-z0-9][a-z0-9_.:-]{0,79}\Z')
_OPAQUE_ID = re.compile(
    r'[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}\Z',
    re.IGNORECASE,
)


def _membership_reader(user_id: str, tenant_id: str) -> MembershipSnapshot | None:
    try:
        membership = MembershipModel.objects.get(user_id=user_id, tenant_id=tenant_id)
    except MembershipModel.DoesNotExist:
        return None
    return MembershipSnapshot(
        id=str(membership.id),
        user_id=str(membership.user_id),
        tenant_id=str(membership.tenant_id),
        role=membership.role,
        is_active=membership.is_active,
    )


def resolve_user_tenant_context(user, selected_tenant_id) -> TenantContext:
    """Resolve a tenant selected by an authenticated user through active membership."""
    if not getattr(user, 'is_authenticated', False) or user.pk is None:
        raise AccessDenied()
    if selected_tenant_id is None:
        raise AccessDenied()

    try:
        return resolve_tenant_context(
            Principal(pk=str(user.pk)),
            str(selected_tenant_id),
            _membership_reader,
        )
    except (ValidationError, TypeError, ValueError):
        raise AccessDenied() from None


def require_permission(
    principal: Principal,
    context: TenantContext,
    permission: Permission | str,
) -> None:
    authorize(principal, context, permission, _membership_reader)


def record_audit_event(
    principal: Principal,
    context: TenantContext,
    *,
    request_id,
    channel: AuditEvent.Channel | str,
    operation: str,
    decision: AuditEvent.Decision | str,
    outcome: AuditEvent.Outcome | str,
    resource_type: str | None = None,
    resource_id: str | None = None,
) -> AuditEvent:
    """Persist a minimal audit fact; prompts and business payloads are never accepted."""
    if not isinstance(context, TenantContext):
        raise AccessDenied()
    if principal is None or not principal.pk or principal.pk != context.user_id:
        raise AccessDenied()

    active_context = resolve_tenant_context(
        principal,
        context.tenant_id,
        _membership_reader,
    )
    if active_context.membership_id != context.membership_id:
        raise AccessDenied()

    try:
        parsed_request_id = uuid.UUID(str(request_id))
        parsed_channel = AuditEvent.Channel(channel)
        parsed_decision = AuditEvent.Decision(decision)
        parsed_outcome = AuditEvent.Outcome(outcome)
    except (TypeError, ValueError):
        raise ValueError('Invalid audit event metadata') from None

    if not isinstance(operation, str) or not _OPERATION_NAME.fullmatch(operation):
        raise ValueError('Invalid audit operation name')
    if parsed_decision == AuditEvent.Decision.DENY and parsed_outcome != AuditEvent.Outcome.DENIED:
        raise ValueError('Denied decisions must have denied outcome')
    if parsed_decision == AuditEvent.Decision.ALLOW and parsed_outcome == AuditEvent.Outcome.DENIED:
        raise ValueError('Allowed decisions cannot have denied outcome')

    if resource_type is not None and (
        not isinstance(resource_type, str) or not _RESOURCE_TYPE.fullmatch(resource_type)
    ):
        raise ValueError('Invalid audit resource type')
    if resource_id is not None and (
        not isinstance(resource_id, str) or not _OPAQUE_ID.fullmatch(resource_id)
    ):
        raise ValueError('Invalid audit resource id')

    return AuditEvent.objects.create(
        membership_id=active_context.membership_id,
        request_id=parsed_request_id,
        channel=parsed_channel,
        operation=operation,
        decision=parsed_decision,
        outcome=parsed_outcome,
        resource_type=resource_type,
        resource_id=resource_id,
    )
