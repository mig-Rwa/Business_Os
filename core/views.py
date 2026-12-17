import json
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from core.access import AccessDenied, Permission, Principal
from core.customers import get_customer, list_customers
from core.equipment import (
    equipment_counts,
    list_equipment,
    validate_equipment_payload,
    validate_equipment_update_payload,
)
from core.fake_model import ChatIntent, ModelAdapterError
from core.model_adapters import get_model_adapter
from core.modules import (
    create_module_draft,
    delete_module_draft,
    preview_module_draft,
    update_module_draft,
)
from core.registry import list_available_operations
from core.models import Customer, Equipment, Membership, ModuleDefinition, Proposal
from core.proposals import (
    ProposalError,
    approve_proposal,
    create_proposal,
    execute_proposal,
    reject_proposal,
)
from core.services import require_permission, resolve_user_tenant_context


def _principal(request) -> Principal:
    return Principal(pk=str(request.user.pk))


def _context(request):
    membership = (
        Membership.objects.filter(user=request.user, is_active=True)
        .select_related('tenant')
        .order_by('created_at')
        .first()
    )
    if membership is None:
        raise PermissionDenied('No active tenant membership')
    return resolve_user_tenant_context(request.user, membership.tenant_id)


def _int_param(request, name: str, default: int) -> int:
    try:
        return int(request.GET.get(name, default))
    except (TypeError, ValueError):
        return default


@login_required
def dashboard(request):
    return redirect('customer_list')


@login_required
def customer_list(request):
    context = _context(request)
    principal = _principal(request)
    query = request.GET.get('q')
    try:
        result = list_customers(
            principal,
            context,
            query=query,
            limit=_int_param(request, 'limit', 50),
            offset=_int_param(request, 'offset', 0),
        )
    except ValueError as exc:
        messages.error(request, str(exc))
        result = list_customers(principal, context, limit=50, offset=0)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    return render(
        request,
        'core/customers.html',
        {'result': result, 'query': query or ''},
    )


@login_required
def customer_propose(request):
    context = _context(request)
    principal = _principal(request)

    if request.method == 'POST':
        name = request.POST.get('name', '')
        try:
            proposal = create_proposal(
                principal,
                context,
                operation='customer.create',
                payload={'name': name},
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Proposal prepared. Review it before execution.')
            return redirect('proposal_detail', proposal_id=proposal.id)

    return render(
        request,
        'core/customer_form.html',
        {'mode': 'create', 'customer': None, 'name': request.POST.get('name', '')},
    )


@login_required
def customer_update_propose(request, customer_id):
    context = _context(request)
    principal = _principal(request)

    if request.method == 'POST':
        name = request.POST.get('name', '')
        try:
            customer = get_customer(principal, context, customer_id)
            proposal = create_proposal(
                principal,
                context,
                operation='customer.update',
                payload={'customer_id': customer_id, 'name': name},
                target_id=customer_id,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Proposal prepared. Review it before execution.')
            return redirect('proposal_detail', proposal_id=proposal.id)

    try:
        customer = get_customer(principal, context, customer_id)
    except ValueError:
        messages.error(request, 'Customer not found')
        customer = None

    return render(
        request,
        'core/customer_form.html',
        {
            'mode': 'update',
            'customer': customer,
            'name': request.POST.get('name', customer['name'] if customer else ''),
        },
    )


@login_required
def equipment_list(request):
    context = _context(request)
    principal = _principal(request)
    status = request.GET.get('status') or None
    try:
        result = list_equipment(
            principal,
            context,
            status=status,
            limit=_int_param(request, 'limit', 50),
            offset=_int_param(request, 'offset', 0),
        )
        counts = equipment_counts(principal, context)
    except ValueError as exc:
        messages.error(request, str(exc))
        result = list_equipment(principal, context, limit=50, offset=0)
        counts = equipment_counts(principal, context)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    return render(
        request,
        'core/equipment.html',
        {'result': result, 'counts': counts, 'status': status or ''},
    )


@login_required
def equipment_propose(request):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    if request.method == 'POST':
        values = {
            'name': request.POST.get('name', '').strip(),
            'serial': request.POST.get('serial', '').strip(),
            'status': request.POST.get('status', '').strip(),
            'next_service': request.POST.get('next_service', '').strip(),
            'customer': request.POST.get('customer', '').strip(),
        }
        payload = {
            'name': values['name'],
            'serial': values['serial'],
            'status': values['status'] or None,
            'next_service': values['next_service'] or None,
            'customer': values['customer'] or None,
        }
        try:
            validate_equipment_payload(principal, context, payload)
            proposal = create_proposal(
                principal,
                context,
                operation='equipment.create',
                payload=payload,
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Proposal prepared. Review it before execution.')
            return redirect('proposal_detail', proposal_id=proposal.id)

    customers = Customer.objects.filter(tenant_id=context.tenant_id).order_by('name')
    return render(
        request,
        'core/equipment_form.html',
        {
            'mode': 'create',
            'equipment': None,
            'customers': customers,
            'values': {
                'name': '',
                'serial': '',
                'status': 'available',
                'next_service': '',
                'customer': '',
            },
        },
    )


@login_required
def equipment_update_propose(request, equipment_id):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    if request.method == 'POST':
        values = {
            'name': request.POST.get('name', '').strip(),
            'serial': request.POST.get('serial', '').strip(),
            'status': request.POST.get('status', '').strip(),
            'next_service': request.POST.get('next_service', '').strip(),
            'customer': request.POST.get('customer', '').strip(),
        }
        payload = {
            'equipment_id': str(equipment_id),
            'name': values['name'],
            'serial': values['serial'],
            'status': values['status'] or None,
            'next_service': values['next_service'] or None,
            'customer': values['customer'] or None,
        }
        try:
            Equipment.objects.get(pk=equipment_id, tenant_id=context.tenant_id)
            validate_equipment_update_payload(
                principal,
                context,
                equipment_id,
                payload,
            )
            proposal = create_proposal(
                principal,
                context,
                operation='equipment.update',
                payload=payload,
                target_id=str(equipment_id),
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Proposal prepared. Review it before execution.')
            return redirect('proposal_detail', proposal_id=proposal.id)

    try:
        equipment = Equipment.objects.get(pk=equipment_id, tenant_id=context.tenant_id)
    except Equipment.DoesNotExist:
        messages.error(request, 'Equipment not found')
        equipment = None

    customers = Customer.objects.filter(tenant_id=context.tenant_id).order_by('name')
    return render(
        request,
        'core/equipment_form.html',
        {
            'mode': 'update',
            'equipment': equipment,
            'customers': customers,
            'values': {
                'name': equipment.name if equipment else '',
                'serial': equipment.serial if equipment else '',
                'status': equipment.status if equipment else 'available',
                'next_service': (
                    equipment.next_service_date.isoformat()
                    if equipment and equipment.next_service_date
                    else ''
                ),
                'customer': str(equipment.customer_id) if equipment and equipment.customer_id else '',
            },
        },
    )


@login_required
def equipment_delete_propose(request, equipment_id):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.EQUIPMENT_WRITE)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    if request.method == 'POST':
        try:
            get_object_or_404(Equipment, pk=equipment_id, tenant_id=context.tenant_id)
            proposal = create_proposal(
                principal,
                context,
                operation='equipment.delete',
                payload={'equipment_id': str(equipment_id)},
                target_id=str(equipment_id),
            )
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Deletion proposal prepared. Review it before execution.')
            return redirect('proposal_detail', proposal_id=proposal.id)

    equipment = get_object_or_404(Equipment, pk=equipment_id, tenant_id=context.tenant_id)
    return render(request, 'core/equipment_delete.html', {'equipment': equipment})


@login_required
def proposal_detail(request, proposal_id):
    context = _context(request)
    principal = _principal(request)
    proposal = get_object_or_404(Proposal, pk=proposal_id, tenant_id=context.tenant_id)
    permission = (
        Permission.CUSTOMER_READ
        if proposal.operation.startswith('customer.')
        else Permission.AUDIT_READ
    )
    try:
        require_permission(principal, context, permission)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    return render(
        request,
        'core/proposal_detail.html',
        {
            'proposal': proposal,
            'execution': getattr(proposal, 'execution', None),
            'idempotency_key': uuid.uuid4().hex,
            'request_id': uuid.uuid4(),
        },
    )


@login_required
def proposal_approve(request, proposal_id):
    context = _context(request)
    principal = _principal(request)
    proposal = get_object_or_404(Proposal, pk=proposal_id, tenant_id=context.tenant_id)

    if request.method != 'POST':
        return redirect('proposal_detail', proposal_id=proposal.id)

    try:
        approve_proposal(principal, context, str(proposal.id))
    except ProposalError as exc:
        messages.error(request, str(exc))
    except AccessDenied:
        messages.error(request, 'Access denied')
    else:
        messages.success(request, 'Proposal approved.')
    return redirect('proposal_detail', proposal_id=proposal.id)


@login_required
def proposal_execute(request, proposal_id):
    context = _context(request)
    principal = _principal(request)
    proposal = get_object_or_404(Proposal, pk=proposal_id, tenant_id=context.tenant_id)

    if request.method != 'POST':
        return redirect('proposal_detail', proposal_id=proposal.id)

    try:
        execute_proposal(
            principal,
            context,
            str(proposal.id),
            idempotency_key=request.POST.get('idempotency_key', ''),
            request_id=request.POST.get('request_id', ''),
        )
    except ProposalError as exc:
        messages.error(request, str(exc))
    except AccessDenied:
        messages.error(request, 'Access denied')
    else:
        messages.success(request, 'Proposal executed successfully.')
    return redirect('proposal_detail', proposal_id=proposal.id)


@login_required
def proposal_reject(request, proposal_id):
    context = _context(request)
    principal = _principal(request)
    proposal = get_object_or_404(Proposal, pk=proposal_id, tenant_id=context.tenant_id)

    if request.method != 'POST':
        return redirect('proposal_detail', proposal_id=proposal.id)

    try:
        reject_proposal(principal, context, str(proposal.id))
    except ProposalError as exc:
        messages.error(request, str(exc))
    except AccessDenied:
        messages.error(request, 'Access denied')
    else:
        messages.success(request, 'Proposal rejected.')
    return redirect('proposal_detail', proposal_id=proposal.id)


@login_required
def module_list(request):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.MODULE_DRAFT)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    try:
        require_permission(principal, context, Permission.MODULE_ACTIVATE)
        can_activate = True
    except AccessDenied:
        can_activate = False

    modules = ModuleDefinition.objects.filter(
        tenant_id=context.tenant_id,
    ).order_by('key')
    return render(
        request,
        'core/modules.html',
        {'modules': modules, 'can_activate': can_activate, 'can_edit': True},
    )


@login_required
def module_create(request):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.MODULE_DRAFT)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    if request.method == 'POST':
        raw = request.POST.get('definition', '')
        try:
            definition = json.loads(raw)
            module = create_module_draft(principal, context, definition)
        except json.JSONDecodeError as exc:
            messages.error(request, f'Invalid JSON: {exc.msg}')
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Module draft prepared.')
            return redirect('module_preview', definition_id=module.id)

    return render(
        request,
        'core/module_form.html',
        {'definition_json': ''},
    )


@login_required
def module_edit(request, definition_id):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.MODULE_DRAFT)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        messages.error(request, 'Module draft not found')
        return redirect('module_list')

    if module.status != ModuleDefinition.Status.DRAFT:
        messages.error(request, 'Active modules cannot be edited')
        return redirect('module_preview', definition_id=module.id)

    if request.method == 'POST':
        raw = request.POST.get('definition', '')
        try:
            updated = update_module_draft(
                principal,
                context,
                module.id,
                json.loads(raw),
            )
        except json.JSONDecodeError as exc:
            messages.error(request, f'Invalid JSON: {exc.msg}')
        except ValueError as exc:
            messages.error(request, str(exc))
        except AccessDenied:
            messages.error(request, 'Access denied')
        else:
            messages.success(request, 'Module draft updated.')
            return redirect('module_preview', definition_id=updated.id)

    return render(
        request,
        'core/module_edit.html',
        {
            'module': module,
            'definition_json': json.dumps(module.definition, indent=2),
        },
    )


@login_required
def module_delete(request, definition_id):
    context = _context(request)
    principal = _principal(request)
    try:
        require_permission(principal, context, Permission.MODULE_DRAFT)
    except AccessDenied:
        raise PermissionDenied('Access denied') from None

    try:
        module = ModuleDefinition.objects.get(
            pk=definition_id,
            tenant_id=context.tenant_id,
        )
    except (ModuleDefinition.DoesNotExist, TypeError, ValueError):
        messages.error(request, 'Module draft not found')
        return redirect('module_list')

    if request.method != 'POST':
        return render(request, 'core/module_delete.html', {'module': module})

    try:
        delete_module_draft(principal, context, module.id)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('module_preview', definition_id=module.id)
    except AccessDenied:
        messages.error(request, 'Access denied')
    else:
        messages.success(request, 'Module draft deleted.')
        return redirect('module_list')


@login_required
def module_preview(request, definition_id):
    context = _context(request)
    principal = _principal(request)
    try:
        preview = preview_module_draft(principal, context, definition_id)
    except ValueError as exc:
        messages.error(request, str(exc))
        return redirect('module_list')

    try:
        require_permission(principal, context, Permission.MODULE_ACTIVATE)
        can_activate = True
    except AccessDenied:
        can_activate = False

    try:
        require_permission(principal, context, Permission.MODULE_DRAFT)
        can_edit = True
    except AccessDenied:
        can_edit = False

    return render(
        request,
        'core/module_preview.html',
        {'preview': preview, 'can_activate': can_activate, 'can_edit': can_edit},
    )


@login_required
def module_activate(request, definition_id):
    context = _context(request)
    principal = _principal(request)

    if request.method != 'POST':
        return redirect('module_preview', definition_id=definition_id)

    if not ModuleDefinition.objects.filter(
        pk=definition_id,
        tenant_id=context.tenant_id,
    ).exists():
        messages.error(request, 'Module draft not found')
        return redirect('module_list')

    try:
        proposal = create_proposal(
            principal,
            context,
            operation='module.activate',
            payload={'definition_id': str(definition_id)},
            target_type='module',
            target_id=str(definition_id),
        )
    except ValueError as exc:
        messages.error(request, str(exc))
    except AccessDenied:
        messages.error(request, 'Access denied')
    else:
        messages.success(request, 'Activation proposal prepared. Review it before execution.')
        return redirect('proposal_detail', proposal_id=proposal.id)

    return redirect('module_preview', definition_id=definition_id)


@login_required
def chat(request):
    context = _context(request)
    principal = _principal(request)
    response = 'How can I help?'
    message = ''
    intent = None
    model_error = False

    if request.method == 'POST':
        message = request.POST.get('message', '')
        try:
            intent = get_model_adapter().parse(message)
            if intent is not None and not isinstance(intent, ChatIntent):
                raise ModelAdapterError('Malformed model output')
        except ModelAdapterError:
            model_error = True
        except Exception:
            model_error = True

        if model_error:
            response = (
                'The model is unavailable or returned malformed output. '
                'The manual dashboards still work.'
            )
        elif intent is None or intent.action == 'help':
            response = (
                'I can help list customers or equipment, prepare a customer-creation '
                'or equipment-creation proposal, or prepare a rename proposal. '
                'Use the dashboards for direct management.'
            )
        elif intent.action == 'list_customers':
            try:
                result = list_customers(principal, context, limit=10)
            except AccessDenied:
                response = 'Access denied'
            else:
                names = ', '.join(item['name'] for item in result['items'][:10])
                response = f"You have {result['total']} customers. First ten: {names or 'none'}."
        elif intent.action == 'list_equipment':
            try:
                result = list_equipment(principal, context, limit=10)
            except AccessDenied:
                response = 'Access denied'
            else:
                names = '; '.join(
                    f"{item['name']} ({item['serial']}, {item['status']})"
                    for item in result['items'][:10]
                )
                response = f"You have {result['total']} equipment items. First ten: {names or 'none'}."
        elif intent.action == 'equipment_counts':
            try:
                counts = equipment_counts(principal, context)
            except AccessDenied:
                response = 'Access denied'
            else:
                by_status = counts['by_status']
                response = (
                    f"Equipment totals: {counts['total']} total; "
                    f"available {by_status['available']}; "
                    f"in use {by_status['in_use']}; "
                    f"maintenance {by_status['maintenance']}."
                )
        elif intent.action == 'list_capabilities':
            capabilities = list_available_operations(principal, context)
            ids = ', '.join(item['capability_id'] for item in capabilities[:20])
            response = f'Available capabilities: {ids or "none"}.'
        elif intent.action == 'create_customer':
            try:
                proposal = create_proposal(
                    principal,
                    context,
                    operation='customer.create',
                    payload={'name': intent.name},
                )
            except ValueError as exc:
                response = f'I could not prepare that proposal: {exc}'
            except AccessDenied:
                response = 'Access denied'
            else:
                url = reverse('proposal_detail', args=[str(proposal.id)])
                response = (
                    f'I prepared a proposal to create customer "{intent.name}". '
                    f'Review and approve it here: {url}'
                )
        elif intent.action == 'create_equipment':
            payload = {
                'name': intent.name,
                'serial': intent.serial,
            }
            if intent.status:
                payload['status'] = intent.status
            if intent.next_service:
                payload['next_service'] = intent.next_service
            if intent.customer:
                payload['customer'] = intent.customer
            try:
                validate_equipment_payload(principal, context, payload)
                proposal = create_proposal(
                    principal,
                    context,
                    operation='equipment.create',
                    payload=payload,
                )
            except ValueError as exc:
                response = f'I could not prepare that proposal: {exc}'
            except AccessDenied:
                response = 'Access denied'
            else:
                url = reverse('proposal_detail', args=[str(proposal.id)])
                response = (
                    f'I prepared a proposal to create equipment '
                    f'"{intent.name}" with serial "{intent.serial}". '
                    f'Review and approve it here: {url}'
                )
        elif intent.action == 'rename_customer':
            customer = Customer.objects.filter(
                tenant_id=context.tenant_id,
                name__iexact=intent.old_name,
            ).first()
            if customer is None:
                response = f'I could not find a customer named "{intent.old_name}" in this tenant.'
            else:
                try:
                    proposal = create_proposal(
                        principal,
                        context,
                        operation='customer.update',
                        payload={'customer_id': str(customer.id), 'name': intent.new_name},
                        target_id=str(customer.id),
                    )
                except ValueError as exc:
                    response = f'I could not prepare that proposal: {exc}'
                except AccessDenied:
                    response = 'Access denied'
                else:
                    url = reverse('proposal_detail', args=[str(proposal.id)])
                    response = (
                        f'I prepared a proposal to rename "{customer.name}" to "{intent.new_name}". '
                        f'Review and approve it here: {url}'
                    )

    return render(
        request,
        'core/chat.html',
        {'response': response, 'message': message},
    )