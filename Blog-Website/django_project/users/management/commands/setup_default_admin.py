from django.conf import settings
from django.contrib.auth.models import User
from django.core.management.base import BaseCommand, CommandError


class Command(BaseCommand):
    help = 'Create the local-development admin account.'

    username = 'dikshant246'
    password = 'Lucky246'

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                'This development admin can only be created when DJANGO_DEBUG=true.'
            )

        user, created = User.objects.get_or_create(
            username=self.username,
            defaults={'is_active': True},
        )
        if created or not user.is_superuser:
            user.is_staff = True
            user.is_superuser = True
            user.is_active = True
            user.set_password(self.password)
            user.save(update_fields=['is_staff', 'is_superuser', 'is_active', 'password'])
            self.stdout.write(
                self.style.SUCCESS(f'Configured local admin account "{self.username}".')
            )
        else:
            self.stdout.write(
                self.style.SUCCESS(
                    f'Admin account "{self.username}" already exists; '
                    'its password was left unchanged.'
                )
            )
