from django.contrib.auth.models import User
from django.core.management.base import BaseCommand

from leaves.models import Profile

# username, password, first name, last name, role
USERS = [
    ('manager', 'manager123', 'Meera', 'Nair', Profile.MANAGER),
    ('rahul', 'rahul123', 'Rahul', 'Sharma', Profile.EMPLOYEE),
    ('priya', 'priya123', 'Priya', 'Reddy', Profile.EMPLOYEE),
    ('arjun', 'arjun123', 'Arjun', 'Kumar', Profile.EMPLOYEE),
]


class Command(BaseCommand):
    help = 'Creates the demo manager and employees (safe to run more than once).'

    def handle(self, *args, **options):
        for username, password, first, last, role in USERS:
            user, created = User.objects.get_or_create(
                username=username, defaults={'first_name': first, 'last_name': last})
            if created:
                user.set_password(password)
                user.save()
            user.profile.role = role
            user.profile.save()
            self.stdout.write(f'{"Created" if created else "Exists "}: {username} ({role})')
