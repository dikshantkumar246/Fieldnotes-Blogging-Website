from django.contrib import admin
from .models import (
    Comment,
    NewsletterEmailQueue,
    NewsletterSubscription,
    Post,
    PostBookmark,
    PostDailyRead,
    TopicTag,
)


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'status', 'is_featured', 'editor_pick', 'date_posted')
    list_filter = ('status', 'is_featured', 'editor_pick', 'date_posted', 'tags')
    search_fields = ('title', 'content', 'author__username')
    filter_horizontal = ('tags',)
    list_select_related = ('author',)
    date_hierarchy = 'date_posted'


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('post', 'author', 'created_at', 'is_approved')
    list_filter = ('is_approved', 'created_at')
    search_fields = ('body', 'author__username', 'post__title')
    list_select_related = ('post', 'author')
    actions = ('approve_comments',)

    @admin.action(description='Approve selected comments')
    def approve_comments(self, request, queryset):
        queryset.update(is_approved=True)


@admin.register(TopicTag)
class TopicTagAdmin(admin.ModelAdmin):
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


admin.site.register(PostBookmark)


@admin.register(PostDailyRead)
class PostDailyReadAdmin(admin.ModelAdmin):
    list_display = ('post', 'day', 'reads')
    list_filter = ('day',)
    search_fields = ('post__title',)
    list_select_related = ('post',)


@admin.register(NewsletterSubscription)
class NewsletterSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('email', 'confirmed_at', 'unsubscribed_at', 'created_at')
    list_filter = ('confirmed_at', 'unsubscribed_at', 'created_at')
    search_fields = ('email',)


@admin.register(NewsletterEmailQueue)
class NewsletterEmailQueueAdmin(admin.ModelAdmin):
    list_display = ('id', 'subscription', 'kind', 'created_at', 'sent_at', 'attempts')
    list_filter = ('kind', 'sent_at', 'created_at')
    list_select_related = ('subscription',)