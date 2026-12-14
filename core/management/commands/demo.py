import os

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError

from core.models import Customer, Membership, Tenant


class Command(BaseCommand):
    help = 'Create a local demo tenant, users, and one customer.'

    def handle(self, *args, **options):
        password = os.environ.get('DEMO_PASSWORD')
        if not password:
            raise CommandError('Set DEMO_PASSWORD before running this command')

        tenant, _ = Tenant.objects.get_or_create(name='Demo Tenant')
        user_model = get_user_model()
        specs = (
            ('owner', Membership.Role.OWNER),
            ('manager', Membership.Role.MANAGER),
            ('staff', Membership.Role.STAFF),
        )

        for username, role in specs:
            user, created = user_model.objects.get_or_create(username=username)
            if created:
                user.set_password(password)
                user.save()
            Membership.objects.get_or_create(tenant=tenant, user=user, defaults={'role': role})

        Customer.objects.get_or_create(tenant=tenant, name='Acme Demo')

        self.stdout.write(self.style.SUCCESS(f'Demo tenant ready: {tenant.name}'))
        self.stdout.write('Logins: owner, manager, staff')
        self.stdout.write('Set DEMO_PASSWORD before running this command; the password is not stored in the project.')