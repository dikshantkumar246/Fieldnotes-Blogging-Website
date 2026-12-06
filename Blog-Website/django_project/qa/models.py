from django.contrib.auth.models import User
from django.db import models
from django.urls import reverse
from django.utils.text import slugify

from blog.models import TopicTag


class Question(models.Model):
    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True, blank=True)
    details = models.TextField()
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='qa_questions',
    )
    topics = models.ManyToManyField(
        TopicTag,
        blank=True,
        related_name='questions',
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    is_closed = models.BooleanField(default=False)

    class Meta:
        ordering = ['-created_at', '-pk']
        indexes = [
            models.Index(
                fields=['is_closed', '-created_at'],
                name='qa_question_open_date_idx',
            ),
            models.Index(
                fields=['author', '-created_at'],
                name='qa_question_author_date_idx',
            ),
        ]

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.title)[:220] or 'question'
            candidate = base_slug
            suffix = 2
            while Question.objects.filter(slug=candidate).exclude(pk=self.pk).exists():
                suffix_text = f'-{suffix}'
                candidate = f'{base_slug[:220 - len(suffix_text)]}{suffix_text}'
                suffix += 1
            self.slug = candidate
        super().save(*args, **kwargs)

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse('qa:question-detail', kwargs={'slug': self.slug})


class Answer(models.Model):
    question = models.ForeignKey(
        Question,
        on_delete=models.CASCADE,
        related_name='answers',
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='qa_answers',
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    upvotes_count = models.IntegerField(default=0)
    is_collapsed = models.BooleanField(default=False)

    class Meta:
        ordering = ['-upvotes_count', '-created_at', '-pk']
        constraints = [
            models.UniqueConstraint(
                fields=['question', 'author'],
                name='qa_unique_question_author',
            ),
        ]
        indexes = [
            models.Index(
                fields=['question', '-upvotes_count', '-created_at'],
                name='qa_answer_rank_idx',
            ),
            models.Index(
                fields=['author', '-created_at'],
                name='qa_answer_author_date_idx',
            ),
        ]

    def __str__(self):
        return f'Answer by {self.author} on {self.question}'
