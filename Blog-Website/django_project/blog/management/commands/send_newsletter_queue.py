from datetime import timedelta
from smtplib import SMTPException

from django.conf import settings
from django.core.mail import send_mail
from django.core.management.base import BaseCommand, CommandError
from django.db.models import F, Q
from django.urls import reverse
from django.utils import timezone

from blog.models import NewsletterEmailQueue
from blog.views import _newsletter_token


class Command(BaseCommand):
    help = 'Send pending newsletter confirmation and welcome emails.'

    def add_arguments(self, parser):
        parser.add_argument('--limit', type=int, default=100)

    def handle(self, *args, **options):
        limit = options['limit']
        if limit < 1:
            raise CommandError('--limit must be at least 1.')
        site_url = getattr(settings, 'SITE_URL', '').rstrip('/')
        if not site_url:
            raise CommandError('Set SITE_URL before sending newsletter emails.')
        sender = settings.DEFAULT_FROM_EMAIL
        if not sender:
            raise CommandError('Set DEFAULT_FROM_EMAIL before sending newsletter emails.')

        now = timezone.now()
        stale_claim = now - timedelta(minutes=10)
        queue_ids = list(
            NewsletterEmailQueue.objects.filter(sent_at__isnull=True).filter(
                Q(claimed_at__isnull=True) | Q(claimed_at__lt=stale_claim)
            ).order_by('created_at').values_list('pk', flat=True)[:limit]
        )
        sent = 0
        for queue_id in queue_ids:
            claimed = NewsletterEmailQueue.objects.filter(
                pk=queue_id,
                sent_at__isnull=True,
            ).filter(
                Q(claimed_at__isnull=True) | Q(claimed_at__lt=stale_claim)
            ).update(claimed_at=now)
            if not claimed:
                continue
            queue = NewsletterEmailQueue.objects.select_related('subscription').get(
                pk=queue_id
            )
            subscription = queue.subscription
            if subscription.unsubscribed_at:
                NewsletterEmailQueue.objects.filter(pk=queue_id).update(
                    sent_at=now,
                    claimed_at=None,
                )
                continue
            subject, body, link = self.build_message(queue, site_url)
            try:
                delivered = send_mail(
                    subject,
                    f'{body}\n\n{link}',
                    sender,
                    [subscription.email],
                    fail_silently=False,
                )
            except (OSError, SMTPException) as exc:
                NewsletterEmailQueue.objects.filter(pk=queue_id).update(
                    claimed_at=None,
                    attempts=F('attempts') + 1,
                )
                raise CommandError(
                    f'Failed to deliver newsletter queue item {queue_id}.'
                ) from exc
            if delivered != 1:
                NewsletterEmailQueue.objects.filter(pk=queue_id).update(
                    claimed_at=None,
                    attempts=F('attempts') + 1,
                )
                raise CommandError(f'Email backend did not deliver queue item {queue_id}.')
            NewsletterEmailQueue.objects.filter(pk=queue_id).update(
                sent_at=timezone.now(),
                claimed_at=None,
                attempts=F('attempts') + 1,
            )
            sent += 1
        self.stdout.write(self.style.SUCCESS(f'Sent {sent} newsletter email(s).'))

    @staticmethod
    def build_message(queue, site_url):
        subscription = queue.subscription
        if queue.kind == NewsletterEmailQueue.Kind.CONFIRMATION:
            token = _newsletter_token(subscription, 'confirm')
            link = site_url + reverse('newsletter-confirm', args=[token])
            return (
                'Confirm your Fieldnotes newsletter subscription',
                'Thanks for your interest in Fieldnotes. Confirm your subscription using this link:',
                link,
            )
        if queue.kind == NewsletterEmailQueue.Kind.WELCOME:
            token = _newsletter_token(subscription, 'unsubscribe')
            link = site_url + reverse('newsletter-unsubscribe', args=[token])
            return (
                'Welcome to Fieldnotes',
                'You are now subscribed to Fieldnotes. To unsubscribe at any time, use this link:',
                link,
            )
        raise CommandError(f'Unsupported newsletter email kind: {queue.kind}.')
