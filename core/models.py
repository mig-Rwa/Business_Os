import uuid

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.db.models import Q
from django.utils import timezone


class Tenant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('name', 'id')

    def __str__(self) -> str:
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        OWNER = 'owner', 'Owner'
        MANAGER = 'manager', 'Manager'
        STAFF = 'staff', 'Staff'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='memberships',
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='tenant_memberships',
    )
    role = models.CharField(max_length=16, choices=Role.choices)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    revoked_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'user'),
                name='uniq_membership_tenant_user',
            ),
            models.CheckConstraint(
                condition=(
                    Q(is_active=True, revoked_at__isnull=True)
                    | Q(is_active=False, revoked_at__isnull=False)
                ),
                name='membership_active_revoked_consistent',
            ),
            models.CheckConstraint(
                condition=Q(role__in=('owner', 'manager', 'staff')),
                name='membership_role_valid',
            ),
        ]
        indexes = [
            models.Index(fields=('user', 'is_active'), name='membership_user_active_idx'),
        ]

    def revoke(self) -> None:
        if not self.is_active:
            return
        self.is_active = False
        self.revoked_at = timezone.now()
        self.save(update_fields=('is_active', 'revoked_at'))

    def __str__(self) -> str:
        return f'{self.user_id}@{self.tenant_id}:{self.role}'


class AppendOnlyAuditQuerySet(models.QuerySet):
    def update(self, **kwargs):
        raise ValidationError('Audit events are append-only')

    def delete(self):
        raise ValidationError('Audit events are append-only')


class AppendOnlyAuditManager(models.Manager.from_queryset(AppendOnlyAuditQuerySet)):
    pass


class Customer(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='customers',
    )
    name = models.CharField(max_length=160)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('name', 'id')
        indexes = [
            models.Index(fields=('tenant', 'name'), name='customer_tenant_name_idx'),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'name'),
                name='uniq_customer_tenant_name',
            ),
        ]

    def __str__(self) -> str:
        return self.name


class ModuleDefinition(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        ACTIVE = 'active', 'Active'
        RETIRED = 'retired', 'Retired'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='module_definitions',
    )
    key = models.CharField(max_length=50)
    label = models.CharField(max_length=120)
    schema_version = models.PositiveIntegerField(default=1)
    definition = models.JSONField()
    definition_hash = models.CharField(max_length=64)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    created_by = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='module_drafts',
    )
    approved_by = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='module_approvals',
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    activated_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'key'),
                name='uniq_module_tenant_key',
            ),
            models.CheckConstraint(
                condition=Q(status__in=('draft', 'active', 'retired')),
                name='module_status_valid',
            ),
        ]
        indexes = [
            models.Index(fields=('tenant', 'status'), name='module_tenant_status_idx'),
        ]


class ModuleDefinitionVersion(models.Model):
    id = models.UUIDField(
        default=uuid.uuid4,
        editable=False,
        primary_key=True,
        serialize=False,
    )
    module = models.ForeignKey(
        ModuleDefinition,
        on_delete=models.CASCADE,
        related_name='versions',
    )
    version = models.PositiveIntegerField()
    definition = models.JSONField()
    definition_hash = models.CharField(max_length=64)
    created_by = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='module_version_creations',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ('version',)
        constraints = [
            models.UniqueConstraint(
                fields=('module', 'version'),
                name='uniq_module_definition_version',
            )
        ]


class Equipment(models.Model):
    class Status(models.TextChoices):
        AVAILABLE = 'available', 'Available'
        IN_USE = 'in_use', 'In use'
        MAINTENANCE = 'maintenance', 'Maintenance'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='equipment',
    )
    module_definition = models.ForeignKey(
        ModuleDefinition,
        on_delete=models.PROTECT,
        related_name='equipment_records',
    )
    name = models.CharField(max_length=160)
    serial = models.CharField(max_length=64)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.AVAILABLE,
    )
    next_service_date = models.DateField(null=True, blank=True)
    customer = models.ForeignKey(
        'Customer',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='equipment',
    )
    created_by = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='equipment_created',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('name', 'serial', 'id')
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'serial'),
                name='uniq_equipment_tenant_serial',
            ),
            models.CheckConstraint(
                condition=Q(status__in=('available', 'in_use', 'maintenance')),
                name='equipment_status_valid',
            ),
        ]
        indexes = [
            models.Index(fields=('tenant', 'status'), name='equipment_tenant_status_idx'),
            models.Index(fields=('tenant', 'customer'), name='equipment_tenant_customer_idx'),
        ]


class Proposal(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        APPROVED = 'approved', 'Approved'
        REJECTED = 'rejected', 'Rejected'
        EXPIRED = 'expired', 'Expired'
        EXECUTING = 'executing', 'Executing'
        EXECUTED = 'executed', 'Executed'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='proposals',
    )
    membership = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='proposals',
    )
    operation = models.CharField(max_length=120)
    payload = models.JSONField()
    payload_hash = models.CharField(max_length=64)
    target_type = models.CharField(max_length=80, null=True, blank=True)
    target_id = models.CharField(max_length=128, null=True, blank=True)
    target_version = models.PositiveIntegerField(default=1)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ('-created_at', 'id')
        indexes = [
            models.Index(
                fields=('tenant', 'status', 'created_at'),
                name='proposal_tenant_status_idx',
            ),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(
                    status__in=(
                        'pending',
                        'approved',
                        'rejected',
                        'expired',
                        'executing',
                        'executed',
                        'failed',
                    )
                ),
                name='proposal_status_valid',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding and self.pk:
            original = (
                Proposal.objects.only(
                    'payload',
                    'payload_hash',
                    'target_type',
                    'target_id',
                    'target_version',
                )
                .get(pk=self.pk)
            )
            for field in ('payload', 'payload_hash', 'target_type', 'target_id', 'target_version'):
                if getattr(original, field) != getattr(self, field):
                    raise ValidationError('Proposal is immutable after creation')
        return super().save(*args, **kwargs)


class Approval(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    proposal = models.OneToOneField(
        Proposal,
        on_delete=models.PROTECT,
        related_name='approval',
    )
    approved_by = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='approvals',
    )
    approved_at = models.DateTimeField(auto_now_add=True)
    payload_hash = models.CharField(max_length=64)
    target_version = models.PositiveIntegerField()

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(target_version__gte=1),
                name='approval_target_version_valid',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Approval is immutable')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Approval is immutable')


class Execution(models.Model):
    class Status(models.TextChoices):
        EXECUTING = 'executing', 'Executing'
        SUCCEEDED = 'succeeded', 'Succeeded'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    tenant = models.ForeignKey(
        Tenant,
        on_delete=models.PROTECT,
        related_name='executions',
    )
    proposal = models.OneToOneField(
        Proposal,
        on_delete=models.PROTECT,
        related_name='execution',
    )
    idempotency_key = models.CharField(max_length=128)
    request_id = models.UUIDField()
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.EXECUTING,
    )
    payload_hash = models.CharField(max_length=64)
    result = models.JSONField(null=True, blank=True)
    error = models.CharField(max_length=500, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=('tenant', 'idempotency_key'),
                name='uniq_execution_tenant_idempotency',
            ),
            models.UniqueConstraint(
                fields=('proposal',),
                name='uniq_execution_proposal',
            ),
            models.CheckConstraint(
                condition=Q(status__in=('executing', 'succeeded', 'failed')),
                name='execution_status_valid',
            ),
        ]


class AuditEvent(models.Model):
    class Channel(models.TextChoices):
        WEB = 'web', 'Web'
        CHAT = 'chat', 'Chat'
        TELEGRAM = 'telegram', 'Telegram'
        SYSTEM = 'system', 'System'

    class Decision(models.TextChoices):
        ALLOW = 'allow', 'Allow'
        DENY = 'deny', 'Deny'

    class Outcome(models.TextChoices):
        SUCCEEDED = 'succeeded', 'Succeeded'
        FAILED = 'failed', 'Failed'
        DENIED = 'denied', 'Denied'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    membership = models.ForeignKey(
        Membership,
        on_delete=models.PROTECT,
        related_name='audit_events',
    )
    request_id = models.UUIDField()
    channel = models.CharField(max_length=16, choices=Channel.choices)
    operation = models.CharField(max_length=120)
    decision = models.CharField(max_length=8, choices=Decision.choices)
    outcome = models.CharField(max_length=12, choices=Outcome.choices)
    resource_type = models.CharField(max_length=80, null=True, blank=True)
    resource_id = models.CharField(max_length=128, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    objects = AppendOnlyAuditManager()

    class Meta:
        ordering = ('created_at', 'id')
        indexes = [
            models.Index(fields=('membership', 'created_at'), name='audit_membership_created_idx'),
            models.Index(fields=('request_id',), name='audit_request_id_idx'),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(channel__in=('web', 'chat', 'telegram', 'system')),
                name='audit_channel_valid',
            ),
            models.CheckConstraint(
                condition=Q(decision__in=('allow', 'deny')),
                name='audit_decision_valid',
            ),
            models.CheckConstraint(
                condition=Q(outcome__in=('succeeded', 'failed', 'denied')),
                name='audit_outcome_valid',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self._state.adding:
            raise ValidationError('Audit events are append-only')
        return super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise ValidationError('Audit events are append-only')
