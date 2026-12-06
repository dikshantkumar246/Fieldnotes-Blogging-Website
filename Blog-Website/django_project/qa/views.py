from django.contrib.auth.mixins import LoginRequiredMixin
from django.db.models import Count, Prefetch
from django.shortcuts import get_object_or_404, redirect
from django.views.generic import CreateView, DetailView, ListView

from .forms import AnswerForm, QuestionForm
from .models import Answer, Question


class QuestionListView(ListView):
    model = Question
    template_name = 'qa/question_list.html'
    context_object_name = 'questions'
    paginate_by = 12

    def get_queryset(self):
        return Question.objects.select_related('author').prefetch_related(
            'topics'
        ).annotate(answer_count=Count('answers')).order_by(
            '-created_at',
            '-pk',
        )


class QuestionDetailView(DetailView):
    model = Question
    template_name = 'qa/question_detail.html'
    context_object_name = 'question'
    slug_field = 'slug'
    slug_url_kwarg = 'slug'

    def get_queryset(self):
        answers = Answer.objects.select_related('author').order_by(
            '-upvotes_count',
            '-created_at',
            '-pk',
        )
        return Question.objects.select_related('author').prefetch_related(
            'topics',
            Prefetch('answers', queryset=answers),
        )

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        if self.request.user.is_authenticated:
            context['user_answer'] = Answer.objects.filter(
                question=self.object,
                author=self.request.user,
            ).first()
        else:
            context['user_answer'] = None
        return context


class QuestionCreateView(LoginRequiredMixin, CreateView):
    model = Question
    form_class = QuestionForm
    template_name = 'qa/question_form.html'

    def form_valid(self, form):
        form.instance.author = self.request.user
        return super().form_valid(form)


class AnswerCreateView(LoginRequiredMixin, CreateView):
    model = Answer
    form_class = AnswerForm
    template_name = 'qa/answer_form.html'

    def get_question(self):
        if not hasattr(self, '_question'):
            self._question = get_object_or_404(
                Question,
                slug=self.kwargs['slug'],
                is_closed=False,
            )
        return self._question

    def get(self, request, *args, **kwargs):
        question = self.get_question()
        if Answer.objects.filter(question=question, author=request.user).exists():
            return redirect(question.get_absolute_url())
        return super().get(request, *args, **kwargs)

    def get_form_kwargs(self):
        kwargs = super().get_form_kwargs()
        kwargs.update(question=self.get_question(), user=self.request.user)
        return kwargs

    def form_valid(self, form):
        form.instance.question = self.get_question()
        form.instance.author = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return f'{self.get_question().get_absolute_url()}#answers'
