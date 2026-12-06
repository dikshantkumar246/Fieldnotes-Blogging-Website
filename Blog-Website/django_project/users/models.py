from io import BytesIO

from PIL import Image, UnidentifiedImageError

from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.db import models

# Create your models here.
class Profile(models.Model):
    user = models.OneToOneField(User,on_delete=models.CASCADE)
    image = models.ImageField(default='pic4.jpg', upload_to='profile_pics')
    bio = models.CharField(max_length=280, blank=True)
    website = models.URLField(max_length=200, blank=True)
    specialization = models.CharField(
        max_length=80,
        blank=True,
        help_text='Self-reported; for example, doctor, teacher, scientist, engineer, or student.',
    )
    organization = models.CharField(
        max_length=120,
        blank=True,
        verbose_name='Organization',
        help_text='Optional. This affiliation is self-reported and is not independently verified.',
    )

    def __str__(self):
        return f'{self.user.username} Profile'

    def save(self, *args, **kwargs):
        if self.image and not self.image._committed:
            try:
                with Image.open(self.image.file) as image:
                    image.load()
                    if image.height > 300 or image.width > 300:
                        image_format = image.format or 'JPEG'
                        image.thumbnail((300, 300))
                        if image_format == 'JPEG' and image.mode not in ('RGB', 'L'):
                            image = image.convert('RGB')
                        output = BytesIO()
                        image.save(output, format=image_format)
                        self.image.save(
                            self.image.name,
                            ContentFile(output.getvalue()),
                            save=False
                        )
            except (UnidentifiedImageError, OSError) as exc:
                raise ValidationError('The uploaded profile image is invalid.') from exc

        super().save(*args, **kwargs)


class AuthorFollow(models.Model):
    follower = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='author_follows',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='author_followers',
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['follower', 'author'],
                name='unique_author_follow',
            ),
            models.CheckConstraint(
                condition=~models.Q(follower=models.F('author')),
                name='prevent_self_author_follow',
            ),
        ]
        indexes = [
            models.Index(fields=['follower', '-created_at'], name='follow_reader_created_idx'),
            models.Index(fields=['author', '-created_at'], name='follow_author_created_idx'),
        ]

    def __str__(self):
        return f'{self.follower} follows {self.author}'