from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.contrib.auth.models import User


class TopicTag(models.Model):
    name = models.CharField(max_length=40, unique=True)
    slug = models.SlugField(max_length=48, unique=True)

    class Meta:
        ordering = ['name']

    def __str__(self):
        return self.name


class Post(models.Model):
    class Status(models.TextChoices):
        DRAFT = 'draft', 'Draft'
        PUBLISHED = 'published', 'Published'

    title = models.CharField(max_length=100)
    content = models.TextField()
    date_posted = models.DateTimeField(default=timezone.now)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(
        max_length=12,
        choices=Status.choices,
        default=Status.PUBLISHED,
        db_index=True,
    )
    cover_image = models.ImageField(
        upload_to='post_covers',
        blank=True,
        null=True,
    )
    is_featured = models.BooleanField(default=False)
    editor_pick = models.BooleanField(default=False)
    author = models.ForeignKey(User, on_delete=models.CASCADE)
    tags = models.ManyToManyField(TopicTag, blank=True, related_name='posts')

    class Meta:
        ordering = ['-date_posted', '-pk']
        indexes = [
            models.Index(fields=['-date_posted', '-id'], name='post_recent_idx'),
            models.Index(fields=['author', '-date_posted'], name='post_author_date_idx'),
            models.Index(fields=['status', '-date_posted'], name='post_status_date_idx'),
            models.Index(fields=['status', 'is_featured'], name='post_featured_idx'),
        ]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('post-detail', kwargs={'pk': self.pk})

    @property
    def reading_minutes(self):
        return max(1, (len(self.content.split()) + 199) // 200)

    @property
    def is_published(self):
        return self.status == self.Status.PUBLISHED


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='comments')
    author = models.ForeignKey(User, on_delete=models.CASCADE, related_name='blog_comments')
    body = models.CharField(max_length=1000)
    created_at = models.DateTimeField(default=timezone.now)
    is_approved = models.BooleanField(default=False)

    class Meta:
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['post', 'is_approved', 'created_at'], name='comment_post_status_idx'),
        ]

    def __str__(self):
        return f'Comment by {self.author} on {self.post}'


class PostBookmark(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='bookmarks')
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='post_bookmarks')
    created_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['post', 'user'], name='unique_post_bookmark'),
        ]
        indexes = [
            models.Index(fields=['user', '-created_at'], name='bookmark_user_date_idx'),
        ]

    def __str__(self):
        return f'{self.user} saved {self.post}'


class PostDailyRead(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name='daily_reads')
    day = models.DateField()
    reads = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=['post', 'day'], name='unique_post_daily_reads'),
        ]
        indexes = [
            models.Index(fields=['day', 'post'], name='post_read_day_post_idx'),
        ]

    def __str__(self):
        return f'{self.post} — {self.day}: {self.reads} session reads'


class NewsletterSubscription(models.Model):
    email = models.EmailField(max_length=254, unique=True)
    consent_at = models.DateTimeField()
    confirmed_at = models.DateTimeField(null=True, blank=True)
    unsubscribed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [
            models.Index(fields=['confirmed_at', 'unsubscribed_at'], name='newsletter_active_idx'),
        ]

    @property
    def is_active(self):
        return self.confirmed_at is not None and self.unsubscribed_at is None

    def __str__(self):
        return self.email


class NewsletterEmailQueue(models.Model):
    class Kind(models.TextChoices):
        CONFIRMATION = 'confirmation', 'Confirmation'
        WELCOME = 'welcome', 'Welcome'

    subscription = models.ForeignKey(
        NewsletterSubscription,
        on_delete=models.CASCADE,
        related_name='queued_emails',
    )
    kind = models.CharField(max_length=20, choices=Kind.choices)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    claimed_at = models.DateTimeField(null=True, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)

    class Meta:
        indexes = [
            models.Index(fields=['sent_at', 'created_at'], name='newsletter_queue_pending_idx'),
        ]

    def __str__(self):
        return f'{self.kind} email for subscription {self.subscription_id}'