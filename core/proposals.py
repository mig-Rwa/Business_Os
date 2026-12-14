import hashlib
import json
import uuid
from datetime import timedelta

from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.utils import timezone

from core.access import Permission, Principal, Role, TenantContext, require_role
from core.models import Approval, AuditEvent, Execution, Proposal
from core.operations import get_operation
from core.services import _membership_reader, record_audit_event, require_permission


class ProposalError(Exception):
    pass


class ProposalNotFound(ProposalError):
    pass


class InvalidProposalState(ProposalError):
    pass


class StaleApproval(ProposalError):
    pass


class IdempotencyConflict(ProposalError):
    pass


class ExecutionFailed(ProposalError):
    pass


class ExpiredProposal(ProposalError):
    pass


def _canonical_json(value: dict) -> str:
    return json.dumps(
        value,
        sort_keys=True,
        separators=(',', ':'),
        ensure_ascii=False,
        allow_nan=False,
    )


def _payload_hash(payload: dict) -> str:
    return hashlib.sha256(_canonical_json(payload).encode('utf-8')).hexdigest()


def create_proposal(
    principal: Principal,
    context: TenantContext,
    *,
    operation: str,
    payload: dict,
    target_type: str | None = None,
    target_id: str | None = None,
    target_version: int = 1,
    ttl_seconds: int = 900,
) -> Proposal:
    if not isinstance(payload, dict):
        raise ValueError('Payload must be an object')
    try:
        _canonical_json(payload)
    except (TypeError, ValueError):
        raise ValueError('Payload must be JSON serializable') from None
    if len(_canonical_json(payload)) > 16_384:
        raise ValueError('Payload is too large')
    if target_version < 1:
        raise ValueError('target_version must be positive')

    spec = get_operation(operation)
    require_permission(principal, context, spec.permission)

    proposal = Proposal.objects.create(
        tenant_id=context.tenant_id,
        membership_id=context.membership_id,
        operation=operation,
        payload=payload,
        payload_hash=_payload_hash(payload),
        target_type=target_type,
        target_id=target_id,
        target_version=target_version,
        status=Proposal.Status.PENDING,
        expires_at=timezone.now() + timedelta(seconds=ttl_seconds),
    )
    record_audit_event(
        principal,
        context,
        request_id=uuid.uuid4(),
        channel=AuditEvent.Channel.WEB,
        operation=f'{operation}.propose',
        decision=AuditEvent.Decision.ALLOW,
        outcome=AuditEvent.Outcome.SUCCEEDED,
        resource_type='proposal',
        resource_id=str(proposal.id),
    )
    return proposal


def approve_proposal(
    principal: Principal,
    context: TenantContext,
    proposal_id: str,
    *,
    approver_role: Role | None = None,
) -> Proposal:
    try:
        proposal = Proposal.objects.get(pk=proposal_id, tenant_id=context.tenant_id)
    except Proposal.DoesNotExist:
        raise ProposalNotFound from None

    spec = get_operation(proposal.operation)
    if approver_role is None:
        approver_role = spec.approver_role
    require_permission(principal, context, spec.permission)
    require_role(principal, context, approver_role, _membership_reader)

    if proposal.status != Proposal.Status.PENDING:
        raise InvalidProposalState('Proposal is not pending')
    if proposal.expires_at <= timezone.now():
        proposal.status = Proposal.Status.EXPIRED
        proposal.save(update_fields=('status', 'updated_at'))
        raise ExpiredProposal('Proposal has expired')
    if Approval.objects.filter(proposal=proposal).exists():
        raise InvalidProposalState('Proposal already has an approval')

    Approval.objects.create(
        proposal=proposal,
        approved_by_id=context.membership_id,
        payload_hash=proposal.payload_hash,
        target_version=proposal.target_version,
    )
    proposal.status = Proposal.Status.APPROVED
    proposal.save(update_fields=('status', 'updated_at'))
    record_audit_event(
        principal,
        context,
        request_id=uuid.uuid4(),
        channel=AuditEvent.Channel.WEB,
        operation=f'{proposal.operation}.approve',
        decision=AuditEvent.Decision.ALLOW,
        outcome=AuditEvent.Outcome.SUCCEEDED,
        resource_type='proposal',
        resource_id=str(proposal.id),
    )
    return proposal


def reject_proposal(
    principal: Principal,
    context: TenantContext,
    proposal_id: str,
    *,
    approver_role: Role | None = None,
) -> Proposal:
    try:
        proposal = Proposal.objects.get(pk=proposal_id, tenant_id=context.tenant_id)
    except Proposal.DoesNotExist:
        raise ProposalNotFound from None

    spec = get_operation(proposal.operation)
    if approver_role is None:
        approver_role = spec.approver_role
    require_permission(principal, context, spec.permission)
    require_role(principal, context, approver_role, _membership_reader)

    if proposal.status != Proposal.Status.PENDING:
        raise InvalidProposalState('Proposal is not pending')

    proposal.status = Proposal.Status.REJECTED
    proposal.save(update_fields=('status', 'updated_at'))
    record_audit_event(
        principal,
        context,
        request_id=uuid.uuid4(),
        channel=AuditEvent.Channel.WEB,
        operation=f'{proposal.operation}.reject',
        decision=AuditEvent.Decision.ALLOW,
        outcome=AuditEvent.Outcome.DENIED,
        resource_type='proposal',
        resource_id=str(proposal.id),
    )
    return proposal


def execute_proposal(
    principal: Principal,
    context: TenantContext,
    proposal_id: str,
    *,
    idempotency_key: str,
    request_id,
) -> dict:
    if not isinstance(idempotency_key, str) or not idempotency_key or len(idempotency_key) > 128:
        raise ValueError('Invalid idempotency key')
    try:
        parsed_request_id = uuid.UUID(str(request_id))
    except (TypeError, ValueError):
        raise ValueError('Invalid request_id') from None

    failure_error = None
    try:
        with transaction.atomic():
            try:
                proposal = Proposal.objects.select_for_update().get(
                    pk=proposal_id,
                    tenant_id=context.tenant_id,
                )
            except Proposal.DoesNotExist:
                raise ProposalNotFound from None

            if proposal.status == Proposal.Status.EXECUTED:
                execution = proposal.execution
                if execution.idempotency_key == idempotency_key:
                    return execution.result
                raise IdempotencyConflict('Proposal already executed with another key')

            if proposal.status not in {
                Proposal.Status.PENDING,
                Proposal.Status.APPROVED,
            }:
                raise InvalidProposalState('Proposal is not pending or approved')
            if proposal.expires_at <= timezone.now():
                proposal.status = Proposal.Status.EXPIRED
                proposal.save(update_fields=('status', 'updated_at'))
                raise ExpiredProposal('Proposal has expired')

            try:
                approval = Approval.objects.select_for_update().get(proposal=proposal)
            except Approval.DoesNotExist:
                raise InvalidProposalState('Proposal has no approval') from None
            if (
                approval.payload_hash != proposal.payload_hash
                or approval.target_version != proposal.target_version
            ):
                raise StaleApproval('Approval no longer matches the proposal')

            spec = get_operation(proposal.operation)
            require_permission(principal, context, spec.permission)

            existing = Execution.objects.filter(
                tenant_id=context.tenant_id,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                if existing.proposal_id != proposal.id:
                    raise IdempotencyConflict('Idempotency key belongs to another proposal')
                if existing.status == Execution.Status.SUCCEEDED:
                    return existing.result
                if existing.status == Execution.Status.FAILED:
                    raise ExecutionFailed(existing.error or 'Previous execution failed')
                raise InvalidProposalState('Execution is already in progress')

            execution = Execution.objects.create(
                tenant_id=context.tenant_id,
                proposal=proposal,
                idempotency_key=idempotency_key,
                request_id=parsed_request_id,
                status=Execution.Status.EXECUTING,
                payload_hash=proposal.payload_hash,
            )

            try:
                result = spec.handler(proposal.payload, principal, context)
            except Exception as exc:
                failure_error = str(exc)[:500]
                transaction.set_rollback(True)
            else:
                execution.status = Execution.Status.SUCCEEDED
                execution.result = result
                execution.completed_at = timezone.now()
                execution.save(update_fields=('status', 'result', 'completed_at'))

                proposal.status = Proposal.Status.EXECUTED
                proposal.save(update_fields=('status', 'updated_at'))

                resource_id = proposal.target_id or str(result.get('customer_id', '')) or None
                record_audit_event(
                    principal,
                    context,
                    request_id=uuid.uuid4(),
                    channel=AuditEvent.Channel.WEB,
                    operation=proposal.operation,
                    decision=AuditEvent.Decision.ALLOW,
                    outcome=AuditEvent.Outcome.SUCCEEDED,
                    resource_type=proposal.target_type,
                    resource_id=resource_id,
                )
                return result
    except IntegrityError:
        existing = Execution.objects.filter(
            tenant_id=context.tenant_id,
            idempotency_key=idempotency_key,
        ).first()
        if existing and existing.status == Execution.Status.SUCCEEDED:
            return existing.result
        if existing and existing.proposal_id == proposal_id:
            raise ExecutionFailed('Concurrent execution failed') from None
        raise IdempotencyConflict('Idempotency key already used') from None

    if failure_error is not None:
        with transaction.atomic():
            proposal = Proposal.objects.select_for_update().get(
                pk=proposal_id,
                tenant_id=context.tenant_id,
            )
            existing = Execution.objects.filter(
                tenant_id=context.tenant_id,
                idempotency_key=idempotency_key,
            ).first()
            if existing:
                if existing.status == Execution.Status.SUCCEEDED:
                    return existing.result
                if existing.proposal_id == proposal.id:
                    raise ExecutionFailed(existing.error or 'Previous execution failed') from None

            execution = Execution.objects.create(
                tenant_id=context.tenant_id,
                proposal=proposal,
                idempotency_key=idempotency_key,
                request_id=parsed_request_id,
                status=Execution.Status.FAILED,
                payload_hash=proposal.payload_hash,
                error=failure_error,
                completed_at=timezone.now(),
            )
            proposal.status = Proposal.Status.FAILED
            proposal.save(update_fields=('status', 'updated_at'))
            record_audit_event(
                principal,
                context,
                request_id=uuid.uuid4(),
                channel=AuditEvent.Channel.WEB,
                operation=proposal.operation,
                decision=AuditEvent.Decision.ALLOW,
                outcome=AuditEvent.Outcome.FAILED,
                resource_type=proposal.target_type,
                resource_id=proposal.target_id,
            )
        raise ExecutionFailed(failure_error)


def get_proposal(
    principal: Principal,
    context: TenantContext,
    proposal_id: str,
) -> Proposal:
    require_permission(principal, context, Permission.AUDIT_READ)
    try:
        return Proposal.objects.get(pk=proposal_id, tenant_id=context.tenant_id)
    except Proposal.DoesNotExist:
        raise ProposalNotFound from None