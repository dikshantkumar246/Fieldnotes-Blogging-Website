from io import BytesIO
from tempfile import TemporaryDirectory

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command, CommandError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image

from .models import Profile
from .forms import MAX_PROFILE_IMAGE_SIZE, validate_profile_image_size


class ProfileTests(TestCase):
    def test_login_page_offers_user_and_admin_sign_in(self):
        response = self.client.get(reverse('login'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('user-login'))
        self.assertContains(response, reverse('admin:login'))

    def test_default_admin_command_creates_superuser_only_in_debug(self):
        with override_settings(DEBUG=True):
            call_command('setup_default_admin')

        admin_user = User.objects.get(username='dikshant246')
        self.assertTrue(admin_user.is_staff)
        self.assertTrue(admin_user.is_superuser)
        self.assertTrue(admin_user.check_password('Lucky246'))

    def test_default_admin_command_promotes_existing_user(self):
        user = User.objects.create_user(
            username='dikshant246',
            password='old-password',
        )

        with override_settings(DEBUG=True):
            call_command('setup_default_admin')

        user.refresh_from_db()
        self.assertTrue(user.is_staff)
        self.assertTrue(user.is_superuser)
        self.assertTrue(user.check_password('Lucky246'))

    def test_default_admin_command_does_not_change_existing_admin_password(self):
        admin_user = User.objects.create_superuser(
            username='dikshant246',
            password='already-secure',
        )

        with override_settings(DEBUG=True):
            call_command('setup_default_admin')

        admin_user.refresh_from_db()
        self.assertTrue(admin_user.check_password('already-secure'))

    def test_default_admin_can_sign_in_to_admin_site(self):
        with override_settings(DEBUG=True):
            call_command('setup_default_admin')

        self.assertTrue(self.client.login(username='dikshant246', password='Lucky246'))
        response = self.client.get(reverse('admin:index'))

        self.assertEqual(response.status_code, 200)

    def test_default_admin_command_is_blocked_outside_debug(self):
        with override_settings(DEBUG=False):
            with self.assertRaises(CommandError):
                call_command('setup_default_admin')

        self.assertFalse(User.objects.filter(username='dikshant246').exists())

    def test_user_creation_creates_profile(self):
        user = User.objects.create_user(username='reader', password='test-password')

        self.assertTrue(Profile.objects.filter(user=user).exists())

    def test_registration_saves_writer_credentials(self):
        response = self.client.post(
            reverse('register'),
            {
                'username': 'writer-demo',
                'email': 'writer@example.com',
                'specialization': 'Teacher',
                'organization': 'Northstar School',
                'password1': 'Try!A-Strong-User-Password-9842',
                'password2': 'Try!A-Strong-User-Password-9842',
            },
        )

        self.assertRedirects(response, reverse('login'))
        profile = Profile.objects.get(user__username='writer-demo')
        self.assertEqual(profile.specialization, 'Teacher')
        self.assertEqual(profile.organization, 'Northstar School')

    def test_profile_page_requires_login(self):
        response = self.client.get(reverse('profile'))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('profile')}",
        )

    def test_user_can_update_profile_details(self):
        user = User.objects.create_user(
            username='reader',
            password='test-password',
            email='old@example.com',
        )
        self.client.force_login(user)

        response = self.client.post(
            reverse('profile'),
            {
                'username': 'updated-reader',
                'email': 'new@example.com',
                'image': '',
                'specialization': 'Research scientist',
                'organization': 'Northstar Labs',
            },
        )

        self.assertRedirects(response, reverse('profile'))
        user.refresh_from_db()
        self.assertEqual(user.username, 'updated-reader')
        self.assertEqual(user.email, 'new@example.com')
        self.assertEqual(user.profile.specialization, 'Research scientist')
        self.assertEqual(user.profile.organization, 'Northstar Labs')

    def test_writer_credentials_display_on_own_profile(self):
        user = User.objects.create_user(username='scientist', password='test-password')
        user.profile.specialization = 'Scientist'
        user.profile.organization = 'Northstar Labs'
        user.profile.save()
        self.client.force_login(user)

        response = self.client.get(reverse('profile'))

        self.assertContains(response, 'class="writer-specialty">Scientist</span>')
        self.assertContains(response, 'Northstar Labs')

    def test_large_profile_image_is_resized(self):
        user = User.objects.create_user(username='image-reader', password='test-password')
        image_buffer = BytesIO()
        Image.new('RGB', (640, 480), color='blue').save(image_buffer, format='JPEG')
        upload = SimpleUploadedFile(
            'avatar.jpg',
            image_buffer.getvalue(),
            content_type='image/jpeg',
        )

        with TemporaryDirectory() as media_root:
            with override_settings(MEDIA_ROOT=media_root):
                profile = user.profile
                profile.image = upload
                profile.save()
                with Image.open(profile.image.path) as saved_image:
                    self.assertLessEqual(saved_image.width, 300)
                    self.assertLessEqual(saved_image.height, 300)

    def test_profile_image_size_limit_rejects_large_uploads(self):
        upload = SimpleUploadedFile(
            'avatar.jpg',
            b'x' * (MAX_PROFILE_IMAGE_SIZE + 1),
            content_type='image/jpeg',
        )

        with self.assertRaises(ValidationError):
            validate_profile_image_size(upload)
