from django.contrib import admin

from .models import Answer, Question


class AnswerInline(admin.TabularInline):
    model = Answer
    extra = 0
    readonly_fields = ('created_at', 'updated_at')


@admin.register(Question)
class QuestionAdmin(admin.ModelAdmin):
    list_display = ('title', 'author', 'is_closed', 'created_at')
    list_filter = ('is_closed', 'created_at', 'topics')
    search_fields = ('title', 'details', 'author__username')
    prepopulated_fields = {'slug': ('title',)}
    inlines = [AnswerInline]


@admin.register(Answer)
class AnswerAdmin(admin.ModelAdmin):
    list_display = ('question', 'author', 'upvotes_count', 'is_collapsed', 'created_at')
    list_filter = ('is_collapsed', 'created_at')
    search_fields = ('body', 'question__title', 'author__username')
