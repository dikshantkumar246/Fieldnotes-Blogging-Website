from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin, UserPassesTestMixin
from django.contrib.auth.models import User
from django.contrib.postgres.search import SearchQuery, SearchVector
from django.core import signing
from django.core.signing import BadSignature, SignatureExpired
from django.db import connection, transaction
from django.db.models import Count, F, OuterRef, Prefetch, Q, Subquery, Sum, Value
from django.db.models.functions import Coalesce
from django.http import HttpRequest, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DeleteView, DetailView, ListView, TemplateView, UpdateView

from users.models import AuthorFollow

from .forms import CommentForm, NewsletterSignupForm, PostForm
from .models import (
    Comment,
    NewsletterEmailQueue,
    NewsletterSubscription,
    Post,
    PostBookmark,
    PostDailyRead,
    TopicTag,
)


class PostListView(ListView):
    model = Post
    template_name = 'blog/home.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        queryset = Post.objects.filter(
            status=Post.Status.PUBLISHED
        ).select_related(
            'author', 'author__profile'
        ).prefetch_related('tags')
        query = self.request.GET.get('q', '').strip()[:100]
        if query:
            if connection.vendor == 'postgresql':
                search = SearchVector('title', weight='A') + SearchVector(
                    'content', weight='B'
                )
                queryset = queryset.annotate(search=search).filter(
                    search=SearchQuery(query, search_type='websearch')
                )
            else:
                queryset = queryset.filter(
                    Q(title__icontains=query) | Q(content__icontains=query)
                )
        elif self.request.resolver_match.url_name == 'blog-home':
            queryset = queryset.exclude(Q(is_featured=True) | Q(editor_pick=True))
        return queryset

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['search_query'] = self.request.GET.get('q', '').strip()[:100]
        context['topic_tags'] = TopicTag.objects.all()
        context['featured_post'] = Post.objects.filter(
            status=Post.Status.PUBLISHED,
            is_featured=True,
        ).select_related('author', 'author__profile').prefetch_related('tags').first()
        context['editor_picks'] = Post.objects.filter(
            status=Post.Status.PUBLISHED,
            editor_pick=True,
        ).select_related('author', 'author__profile').prefetch_related('tags').exclude(
            pk=getattr(context['featured_post'], 'pk', None)
        )[:3]
        recent_read_counts = PostDailyRead.objects.filter(
            post_id=OuterRef('pk'),
            day__gte=timezone.localdate() - timedelta(days=6),
        ).values('post_id').annotate(total=Sum('reads')).values('total')[:1]
        context['popular_posts'] = Post.objects.filter(
            status=Post.Status.PUBLISHED,
        ).annotate(
            weekly_reads=Coalesce(Subquery(recent_read_counts), Value(0))
        ).filter(
            weekly_reads__gt=0
        ).select_related(
            'author', 'author__profile'
        ).prefetch_related('tags').order_by('-weekly_reads', '-date_posted')[:3]
        return context


class UserPostListView(PostListView):
    template_name = 'blog/user_posts.html'

    def get_queryset(self):
        self.profile_author = get_object_or_404(
            User.objects.select_related('profile').annotate(
                follower_count=Count('author_followers', distinct=True),
                article_count=Count(
                    'post',
                    filter=Q(post__status=Post.Status.PUBLISHED),
                    distinct=True,
                ),
            ),
            username=self.kwargs['username'],
        )
        return super().get_queryset().filter(author=self.profile_author)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['profile_author'] = self.profile_author
        context['is_following'] = (
            self.request.user.is_authenticated
            and AuthorFollow.objects.filter(
                follower=self.request.user,
                author=self.profile_author,
            ).exists()
        )
        return context


class TopicPostListView(PostListView):
    template_name = 'blog/topic_posts.html'

    def get_queryset(self):
        self.topic_tag = get_object_or_404(TopicTag, slug=self.kwargs['slug'])
        return super().get_queryset().filter(tags=self.topic_tag)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['active_topic'] = self.topic_tag
        return context


class PostDetailView(DetailView):
    model = Post
    queryset = Post.objects.select_related(
        'author', 'author__profile'
    ).prefetch_related(
        'tags',
        Prefetch(
            'comments',
            queryset=Comment.objects.filter(is_approved=True).select_related('author'),
            to_attr='approved_comments',
        ),
    )

    def get_queryset(self):
        queryset = super().get_queryset()
        if self.request.user.is_authenticated:
            return queryset.filter(
                Q(status=Post.Status.PUBLISHED) | Q(author=self.request.user)
            )
        return queryset.filter(status=Post.Status.PUBLISHED)

    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        if self.object.is_published and self.object.author_id != request.user.id:
            self.record_read(self.object)
        return response

    def record_read(self, post):
        today = timezone.localdate()
        seen = self.request.session.get('read_posts', {})
        if seen.get('day') != today.isoformat():
            seen = {'day': today.isoformat(), 'ids': []}
        if post.pk in seen['ids'] or len(seen['ids']) >= 200:
            return
        with transaction.atomic():
            read_row, _ = PostDailyRead.objects.get_or_create(
                post=post,
                day=today,
                defaults={'reads': 0},
            )
            PostDailyRead.objects.filter(pk=read_row.pk).update(reads=F('reads') + 1)
        seen['ids'].append(post.pk)
        self.request.session['read_posts'] = seen

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context['comment_form'] = CommentForm()
        context['comment_count'] = len(self.object.approved_comments)
        context['own_pending_comments'] = (
            Comment.objects.filter(
                post=self.object,
                author=self.request.user,
                is_approved=False,
            ).order_by('created_at')
            if self.request.user.is_authenticated
            else Comment.objects.none()
        )
        context['is_bookmarked'] = (
            self.request.user.is_authenticated
            and PostBookmark.objects.filter(
                post=self.object,
                user=self.request.user,
            ).exists()
        )
        context['is_following_author'] = (
            self.request.user.is_authenticated
            and self.request.user != self.object.author
            and AuthorFollow.objects.filter(
                follower=self.request.user,
                author=self.object.author,
            ).exists()
        )
        context['related_posts'] = Post.objects.filter(
            status=Post.Status.PUBLISHED,
            tags__in=self.object.tags.all(),
        ).exclude(
            pk=self.object.pk,
        ).select_related(
            'author', 'author__profile'
        ).prefetch_related('tags').distinct()[:3]
        context['canonical_url'] = self.request.build_absolute_uri(
            self.object.get_absolute_url()
        )
        context['article_schema'] = {
            '@context': 'https://schema.org',
            '@type': 'BlogPosting',
            'headline': self.object.title,
            'datePublished': (self.object.published_at or self.object.date_posted).isoformat(),
            'dateModified': self.object.updated_at.isoformat(),
            'author': {
                '@type': 'Person',
                'name': self.object.author.get_full_name() or self.object.author.username,
            },
            'mainEntityOfPage': context['canonical_url'],
        }
        if self.object.cover_image:
            context['article_schema']['image'] = self.request.build_absolute_uri(
                self.object.cover_image.url
            )
        return context


class PostCreateView(LoginRequiredMixin, CreateView):
    model = Post
    form_class = PostForm

    def form_valid(self, form):
        form.instance.author = self.request.user
        if form.instance.status == Post.Status.PUBLISHED:
            form.instance.published_at = timezone.now()
        return super().form_valid(form)


class PostUpdateView(LoginRequiredMixin, UserPassesTestMixin, UpdateView):
    model = Post
    form_class = PostForm

    def form_valid(self, form):
        form.instance.author = self.request.user
        if form.instance.status == Post.Status.PUBLISHED and not form.instance.published_at:
            form.instance.published_at = timezone.now()
        return super().form_valid(form)

    def test_func(self):
        return self.request.user == self.get_object().author


class PostDeleteView(LoginRequiredMixin, UserPassesTestMixin, DeleteView):
    model = Post
    success_url = '/'

    def test_func(self):
        return self.request.user == self.get_object().author


class BookmarkListView(LoginRequiredMixin, ListView):
    template_name = 'blog/bookmarks.html'
    context_object_name = 'posts'
    paginate_by = 9

    def get_queryset(self):
        return Post.objects.filter(
            bookmarks__user=self.request.user,
            status=Post.Status.PUBLISHED,
        ).select_related(
            'author', 'author__profile'
        ).prefetch_related('tags').order_by('-bookmarks__created_at', '-pk')


class AuthorDashboardView(LoginRequiredMixin, ListView):
    template_name = 'blog/dashboard.html'
    context_object_name = 'posts'
    paginate_by = 10

    def get_queryset(self):
        read_totals = PostDailyRead.objects.filter(
            post_id=OuterRef('pk')
        ).values('post_id').annotate(total=Sum('reads')).values('total')
        return Post.objects.filter(author=self.request.user).annotate(
            read_count=Coalesce(Subquery(read_totals), Value(0)),
            approved_comment_count=Count(
                'comments',
                filter=Q(comments__is_approved=True),
                distinct=True,
            ),
        ).order_by('-updated_at', '-pk')

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.update(Post.objects.filter(author=self.request.user).aggregate(
            published_count=Count('pk', filter=Q(status=Post.Status.PUBLISHED)),
            draft_count=Count('pk', filter=Q(status=Post.Status.DRAFT)),
        ))
        context['total_reads'] = PostDailyRead.objects.filter(
            post__author=self.request.user
        ).aggregate(total=Coalesce(Sum('reads'), Value(0)))['total']
        context['follower_count'] = AuthorFollow.objects.filter(
            author=self.request.user
        ).count()
        return context


class FollowedAuthorsView(LoginRequiredMixin, ListView):
    template_name = 'blog/followed_authors.html'
    context_object_name = 'authors'
    paginate_by = 18

    def get_queryset(self):
        return User.objects.filter(
            author_followers__follower=self.request.user
        ).select_related('profile').annotate(
            follower_count=Count('author_followers', distinct=True),
            article_count=Count(
                'post',
                filter=Q(post__status=Post.Status.PUBLISHED),
                distinct=True,
            ),
        ).order_by('username')


class NewsletterSignupView(TemplateView):
    template_name = 'blog/newsletter.html'

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context.setdefault('form', NewsletterSignupForm())
        return context

    def post(self, request, *args, **kwargs):
        form = NewsletterSignupForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            subscription, created = NewsletterSubscription.objects.get_or_create(
                email=email,
                defaults={'consent_at': timezone.now()},
            )
            if not created and subscription.is_active:
                messages.info(request, 'That address is already subscribed.')
            else:
                subscription.consent_at = timezone.now()
                subscription.confirmed_at = None
                subscription.unsubscribed_at = None
                subscription.save(update_fields=[
                    'consent_at', 'confirmed_at', 'unsubscribed_at'
                ])
                NewsletterEmailQueue.objects.create(
                    subscription=subscription,
                    kind=NewsletterEmailQueue.Kind.CONFIRMATION,
                )
                messages.success(
                    request,
                    'Check your inbox for a confirmation link to finish subscribing.',
                )
            return redirect('newsletter')
        return self.render_to_response(self.get_context_data(form=form))


def _newsletter_token(subscription, purpose):
    return signing.dumps(
        {'subscription_id': subscription.pk},
        salt=f'fieldnotes-newsletter-{purpose}',
    )


def newsletter_confirm(request: HttpRequest, token: str) -> HttpResponse:
    try:
        payload = signing.loads(
            token,
            salt='fieldnotes-newsletter-confirm',
            max_age=60 * 60 * 24 * 3,
        )
    except (BadSignature, SignatureExpired):
        return render(request, 'blog/newsletter_status.html', {
            'status_title': 'This link is no longer valid',
            'status_message': 'Request a fresh confirmation from the newsletter form.',
            'status_action_url': reverse('newsletter'),
            'status_action_label': 'Back to newsletter',
        }, status=400)
    subscription = get_object_or_404(
        NewsletterSubscription,
        pk=payload.get('subscription_id'),
    )
    if request.method == 'POST':
        if not subscription.is_active:
            subscription.confirmed_at = timezone.now()
            subscription.unsubscribed_at = None
            subscription.save(update_fields=['confirmed_at', 'unsubscribed_at'])
            NewsletterEmailQueue.objects.create(
                subscription=subscription,
                kind=NewsletterEmailQueue.Kind.WELCOME,
            )
            messages.success(request, 'You’re confirmed for the Fieldnotes newsletter.')
        else:
            messages.info(request, 'This address is already subscribed.')
        return redirect('blog-home')
    return render(request, 'blog/newsletter_confirm.html', {
        'token': token,
        'subscription_email': subscription.email,
        'action_title': 'Confirm your subscription',
        'action_message': 'Confirm that you want to receive occasional Fieldnotes emails.',
        'action_label': 'Confirm subscription',
    })


def newsletter_unsubscribe(request: HttpRequest, token: str) -> HttpResponse:
    try:
        payload = signing.loads(
            token,
            salt='fieldnotes-newsletter-unsubscribe',
            max_age=60 * 60 * 24 * 365,
        )
    except (BadSignature, SignatureExpired):
        return render(request, 'blog/newsletter_status.html', {
            'status_title': 'This unsubscribe link is no longer valid',
            'status_message': 'Please contact the site team for help with this subscription.',
            'status_action_url': reverse('blog-home'),
            'status_action_label': 'Back to Fieldnotes',
        }, status=400)
    subscription = get_object_or_404(
        NewsletterSubscription,
        pk=payload.get('subscription_id'),
    )
    if request.method == 'POST':
        subscription.unsubscribed_at = timezone.now()
        subscription.save(update_fields=['unsubscribed_at'])
        messages.success(request, 'You have been unsubscribed from the newsletter.')
        return redirect('blog-home')
    return render(request, 'blog/newsletter_confirm.html', {
        'token': token,
        'subscription_email': subscription.email,
        'action_title': 'Unsubscribe from Fieldnotes?',
        'action_message': 'Confirm if you no longer want to receive newsletter emails.',
        'action_label': 'Unsubscribe',
    })


@login_required
@require_POST
def toggle_follow(request: HttpRequest, username: str) -> HttpResponse:
    author = get_object_or_404(User, username=username)
    if author.pk == request.user.pk:
        messages.error(request, 'You cannot follow your own author profile.')
        return redirect('user-posts', username=author.username)
    with transaction.atomic():
        follow, created = AuthorFollow.objects.get_or_create(
            follower=request.user,
            author=author,
        )
        if not created:
            follow.delete()
    if created:
        messages.success(request, f'You are now following {author.username}.')
    else:
        messages.info(request, f'You unfollowed {author.username}.')
    return redirect(request.META.get('HTTP_REFERER') or reverse(
        'user-posts',
        kwargs={'username': author.username},
    ))


@login_required
@require_POST
def create_comment(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
    form = CommentForm(request.POST)
    if form.is_valid():
        comment = form.save(commit=False)
        comment.post = post
        comment.author = request.user
        comment.save()
        messages.success(
            request,
            'Your comment is awaiting review and will appear after it is approved.',
        )
    else:
        messages.error(request, 'Please enter a comment of 1,000 characters or fewer.')
    return redirect(f'{post.get_absolute_url()}#comments')


@login_required
@require_POST
def toggle_bookmark(request: HttpRequest, pk: int) -> HttpResponse:
    post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
    with transaction.atomic():
        bookmark, created = PostBookmark.objects.get_or_create(
            post=post,
            user=request.user,
        )
        if not created:
            bookmark.delete()
    if created:
        messages.success(request, 'Post saved to your reading list.')
    else:
        messages.info(request, 'Post removed from your reading list.')
    return redirect(f'{post.get_absolute_url()}#post-actions')


def about(request):
    return render(request, 'blog/about.html')
