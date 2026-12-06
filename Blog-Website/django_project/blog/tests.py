from django.contrib.auth.models import User
from django.core import mail
from django.core.management import call_command
from django.test import Client, TestCase, override_settings
from django.urls import reverse

from users.models import AuthorFollow

from .models import (
    Comment,
    NewsletterEmailQueue,
    NewsletterSubscription,
    Post,
    PostBookmark,
    PostDailyRead,
    TopicTag,
)
from .views import _newsletter_token


class PostViewTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username='author', password='test-password')
        self.other_user = User.objects.create_user(username='other', password='test-password')
        self.post = Post.objects.create(
            title='First post',
            content='Post body',
            author=self.author,
        )

    def test_home_lists_posts_with_pagination(self):
        for number in range(9):
            Post.objects.create(
                title=f'Post {number}',
                content='Post body',
                author=self.author,
            )

        response = self.client.get(reverse('blog-home'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context['posts']), 9)
        self.assertTrue(response.context['is_paginated'])
        self.assertEqual(response.context['page_obj'].paginator.count, 10)

    def test_search_matches_post_title_and_content(self):
        Post.objects.create(
            title='A quiet title',
            content='This story explains database indexing.',
            author=self.author,
        )

        response = self.client.get(reverse('blog-home'), {'q': 'database'})

        self.assertEqual(response.status_code, 200)
        self.assertEqual([post.title for post in response.context['posts']], ['A quiet title'])

    def test_topic_page_only_shows_posts_with_topic(self):
        topic = TopicTag.objects.create(name='Django', slug='django')
        tagged_post = Post.objects.create(
            title='Django guide',
            content='Body',
            author=self.author,
        )
        tagged_post.tags.add(topic)

        response = self.client.get(reverse('topic-posts', kwargs={'slug': topic.slug}))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [tagged_post])

    def test_user_posts_only_shows_selected_author(self):
        Post.objects.create(title='Other post', content='Body', author=self.other_user)

        response = self.client.get(
            reverse('user-posts', kwargs={'username': self.author.username})
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['posts']), [self.post])

    def test_post_creation_requires_login(self):
        response = self.client.get(reverse('post-create'))

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('post-create')}",
        )

    def test_only_author_can_update_or_delete_post(self):
        self.client.force_login(self.other_user)

        update_response = self.client.get(
            reverse('post-update', kwargs={'pk': self.post.pk})
        )
        delete_response = self.client.get(
            reverse('post-delete', kwargs={'pk': self.post.pk})
        )

        self.assertEqual(update_response.status_code, 403)
        self.assertEqual(delete_response.status_code, 403)
        self.assertTrue(Post.objects.filter(pk=self.post.pk).exists())

    def test_author_can_update_post(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse('post-update', kwargs={'pk': self.post.pk}),
            {
                'title': 'Updated title',
                'content': 'Updated body',
                'status': Post.Status.PUBLISHED,
            },
        )

        self.assertRedirects(response, reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.post.refresh_from_db()
        self.assertEqual(self.post.title, 'Updated title')

    def test_author_can_delete_post(self):
        self.client.force_login(self.author)

        response = self.client.post(
            reverse('post-delete', kwargs={'pk': self.post.pk})
        )

        self.assertRedirects(response, reverse('blog-home'))
        self.assertFalse(Post.objects.filter(pk=self.post.pk).exists())

    def test_guest_cannot_submit_comment(self):
        response = self.client.post(
            reverse('post-comment', kwargs={'pk': self.post.pk}),
            {'body': 'A useful thought.'},
        )

        self.assertRedirects(
            response,
            f"{reverse('login')}?next={reverse('post-comment', kwargs={'pk': self.post.pk})}",
        )
        self.assertFalse(Comment.objects.filter(post=self.post).exists())

    def test_comments_are_moderated_before_public_display(self):
        self.client.force_login(self.other_user)
        response = self.client.post(
            reverse('post-comment', kwargs={'pk': self.post.pk}),
            {'body': 'A useful thought.'},
        )

        comment = Comment.objects.get(post=self.post)
        self.assertFalse(comment.is_approved)
        self.assertRedirects(
            response,
            f"{reverse('post-detail', kwargs={'pk': self.post.pk})}#comments",
        )
        self.client.logout()
        detail_response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.assertNotContains(detail_response, 'A useful thought.')

        self.client.force_login(self.other_user)
        comment.is_approved = True
        comment.save(update_fields=['is_approved'])
        detail_response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.assertContains(detail_response, 'A useful thought.')

    def test_writer_can_see_own_pending_reader_note(self):
        self.client.force_login(self.other_user)
        self.client.post(
            reverse('post-comment', kwargs={'pk': self.post.pk}),
            {'body': 'My note awaiting review.'},
        )

        writer_response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.assertContains(writer_response, 'My note awaiting review.')
        self.assertContains(writer_response, 'Only you can see it until it is approved.')

        self.client.logout()
        public_response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.assertNotContains(public_response, 'My note awaiting review.')

    def test_writer_credentials_show_with_post_author(self):
        self.author.profile.specialization = 'Engineer'
        self.author.profile.organization = 'Northstar Labs'
        self.author.profile.save()

        detail_response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))
        self.assertContains(detail_response, 'class="writer-specialty">Engineer</span>')
        self.assertContains(detail_response, 'Northstar Labs')

        home_response = self.client.get(reverse('blog-home'))
        self.assertContains(home_response, 'class="writer-specialty">Engineer</span>')
        self.assertContains(home_response, 'Northstar Labs')

    def test_bookmark_can_be_saved_removed_and_listed(self):
        self.client.force_login(self.author)
        bookmark_url = reverse('post-bookmark', kwargs={'pk': self.post.pk})

        saved = self.client.post(bookmark_url)
        self.assertRedirects(
            saved,
            f"{reverse('post-detail', kwargs={'pk': self.post.pk})}#post-actions",
        )
        self.assertTrue(PostBookmark.objects.filter(post=self.post, user=self.author).exists())

        list_response = self.client.get(reverse('bookmarks'))
        self.assertEqual(list(list_response.context['posts']), [self.post])

        self.client.post(bookmark_url)
        self.assertFalse(PostBookmark.objects.filter(post=self.post, user=self.author).exists())

    def test_post_detail_shows_tags_and_reading_time(self):
        topic = TopicTag.objects.create(name='Writing', slug='writing')
        self.post.tags.add(topic)

        response = self.client.get(reverse('post-detail', kwargs={'pk': self.post.pk}))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Writing')
        self.assertEqual(response.context['object'].reading_minutes, 1)


class PublicationWorkflowTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(username='writer', password='test-password')
        self.reader = User.objects.create_user(username='reader', password='test-password')
        self.published = Post.objects.create(
            title='Published story',
            content='An article',
            author=self.author,
        )
        self.draft = Post.objects.create(
            title='Private draft',
            content='Still in progress',
            author=self.author,
            status=Post.Status.DRAFT,
        )

    def test_public_views_hide_drafts_but_author_can_preview(self):
        home = self.client.get(reverse('blog-home'))
        archive = self.client.get(
            reverse('user-posts', kwargs={'username': self.author.username})
        )
        detail = self.client.get(reverse('post-detail', kwargs={'pk': self.draft.pk}))

        self.assertContains(home, self.published.title)
        self.assertNotContains(home, self.draft.title)
        self.assertEqual(list(archive.context['posts']), [self.published])
        self.assertEqual(detail.status_code, 404)

        self.client.force_login(self.author)
        preview = self.client.get(reverse('post-detail', kwargs={'pk': self.draft.pk}))
        self.assertEqual(preview.status_code, 200)
        self.assertContains(preview, 'noindex,nofollow')
        self.assertContains(preview, 'Draft preview')

    def test_author_dashboard_only_contains_current_users_posts(self):
        Post.objects.create(
            title='Reader draft',
            content='Private',
            author=self.reader,
            status=Post.Status.DRAFT,
        )
        PostDailyRead.objects.create(post=self.published, day='2026-01-01', reads=12)
        Comment.objects.create(
            post=self.published,
            author=self.reader,
            body='Approved response',
            is_approved=True,
        )
        Comment.objects.create(
            post=self.published,
            author=self.reader,
            body='Pending response',
            is_approved=False,
        )

        self.client.force_login(self.author)
        response = self.client.get(reverse('author-dashboard'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            {post.pk for post in response.context['posts']},
            {self.published.pk, self.draft.pk},
        )
        dashboard_post = next(
            post for post in response.context['posts'] if post.pk == self.published.pk
        )
        self.assertEqual(dashboard_post.read_count, 12)
        self.assertEqual(dashboard_post.approved_comment_count, 1)
        self.assertEqual(response.context['draft_count'], 1)
        self.assertEqual(response.context['published_count'], 1)
        self.assertEqual(response.context['total_reads'], 12)

    def test_following_toggles_and_self_follow_is_rejected(self):
        self.client.force_login(self.reader)
        follow_url = reverse('author-follow', kwargs={'username': self.author.username})

        self.client.post(follow_url)
        self.assertTrue(
            AuthorFollow.objects.filter(follower=self.reader, author=self.author).exists()
        )
        self.client.post(follow_url)
        self.assertFalse(
            AuthorFollow.objects.filter(follower=self.reader, author=self.author).exists()
        )

        self.client.post(
            reverse('author-follow', kwargs={'username': self.reader.username})
        )
        self.assertFalse(AuthorFollow.objects.filter(follower=self.reader).exists())

    def test_followed_author_page_only_contains_followed_profiles(self):
        AuthorFollow.objects.create(follower=self.reader, author=self.author)
        self.client.force_login(self.reader)

        response = self.client.get(reverse('followed-authors'))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(list(response.context['authors']), [self.author])

    def test_reads_are_session_deduplicated_and_exclude_authors(self):
        url = reverse('post-detail', kwargs={'pk': self.published.pk})

        self.client.get(url)
        self.client.get(url)
        read_row = PostDailyRead.objects.get(post=self.published)
        self.assertEqual(read_row.reads, 1)

        another_reader = Client()
        another_reader.get(url)
        read_row.refresh_from_db()
        self.assertEqual(read_row.reads, 2)

        author_client = Client()
        author_client.force_login(self.author)
        author_client.get(url)
        read_row.refresh_from_db()
        self.assertEqual(read_row.reads, 2)

    def test_sitemap_includes_only_published_articles(self):
        response = self.client.get(reverse('sitemap'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse('post-detail', kwargs={'pk': self.published.pk}))
        self.assertNotContains(response, reverse('post-detail', kwargs={'pk': self.draft.pk}))

    def test_robots_txt_advertises_sitemap(self):
        response = self.client.get(reverse('robots-txt'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, '/sitemap.xml')


@override_settings(
    EMAIL_BACKEND='django.core.mail.backends.locmem.EmailBackend',
    DEFAULT_FROM_EMAIL='hello@example.com',
    SITE_URL='https://fieldnotes.example',
)
class NewsletterWorkflowTests(TestCase):
    def test_signup_requires_consent_and_queues_confirmation_without_sending_inline(self):
        response = self.client.post(
            reverse('newsletter'),
            {'email': '  Reader@Example.com  '},
        )

        self.assertEqual(response.status_code, 200)
        self.assertFalse(NewsletterSubscription.objects.exists())
        self.assertFalse(NewsletterEmailQueue.objects.exists())

        response = self.client.post(
            reverse('newsletter'),
            {'email': '  Reader@Example.com  ', 'consent': 'on'},
        )

        self.assertRedirects(response, reverse('newsletter'))
        subscription = NewsletterSubscription.objects.get()
        self.assertEqual(subscription.email, 'reader@example.com')
        self.assertIsNone(subscription.confirmed_at)
        self.assertEqual(
            NewsletterEmailQueue.objects.filter(
                kind=NewsletterEmailQueue.Kind.CONFIRMATION
            ).count(),
            1,
        )
        self.assertEqual(mail.outbox, [])

    def test_email_queue_delivers_confirmation_and_welcome(self):
        subscription = NewsletterSubscription.objects.create(
            email='reader@example.com',
            consent_at='2026-01-01T12:00:00Z',
        )
        NewsletterEmailQueue.objects.create(
            subscription=subscription,
            kind=NewsletterEmailQueue.Kind.CONFIRMATION,
        )

        call_command('send_newsletter_queue')

        self.assertEqual(len(mail.outbox), 1)
        self.assertIn('/newsletter/confirm/', mail.outbox[0].body)
        queue_item = NewsletterEmailQueue.objects.get()
        self.assertIsNotNone(queue_item.sent_at)
        self.assertEqual(queue_item.attempts, 1)

    def test_confirmation_and_unsubscribe_are_post_confirmed(self):
        subscription = NewsletterSubscription.objects.create(
            email='reader@example.com',
            consent_at='2026-01-01T12:00:00Z',
        )
        confirmation_url = reverse(
            'newsletter-confirm',
            kwargs={'token': _newsletter_token(subscription, 'confirm')},
        )
        self.assertEqual(self.client.get(confirmation_url).status_code, 200)
        confirmed = self.client.post(confirmation_url)
        self.assertRedirects(confirmed, reverse('blog-home'))
        subscription.refresh_from_db()
        self.assertTrue(subscription.is_active)
        self.assertTrue(
            NewsletterEmailQueue.objects.filter(
                subscription=subscription,
                kind=NewsletterEmailQueue.Kind.WELCOME,
            ).exists()
        )

        unsubscribe_url = reverse(
            'newsletter-unsubscribe',
            kwargs={'token': _newsletter_token(subscription, 'unsubscribe')},
        )
        self.assertEqual(self.client.get(unsubscribe_url).status_code, 200)
        unsubscribed = self.client.post(unsubscribe_url)
        self.assertRedirects(unsubscribed, reverse('blog-home'))
        subscription.refresh_from_db()
        self.assertFalse(subscription.is_active)

    def test_invalid_confirmation_token_is_rejected(self):
        response = self.client.get(
            reverse('newsletter-confirm', kwargs={'token': 'invalid-token'})
        )

        self.assertEqual(response.status_code, 400)
