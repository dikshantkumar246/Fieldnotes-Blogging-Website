from django.contrib.auth.models import User
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse

from blog.models import TopicTag

from .models import Answer, Question


class QuestionViewTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username='author',
            password='test-password',
        )
        self.reader = User.objects.create_user(
            username='reader',
            password='test-password',
        )
        self.topic = TopicTag.objects.create(name='Django', slug='django')

    def test_question_list_displays_questions_and_answer_counts(self):
        question = Question.objects.create(
            title='How does Django work?',
            details='A question about the framework.',
            author=self.author,
        )
        Answer.objects.create(
            question=question,
            author=self.reader,
            body='It is a Python web framework.',
        )

        response = self.client.get(reverse('qa:question-list'))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'How does Django work?')
        self.assertContains(response, '1 answer')
        self.assertEqual(response.context['questions'][0].answer_count, 1)

    def test_question_detail_displays_topics_and_answers(self):
        question = Question.objects.create(
            title='How should I organize an app?',
            details='Please share a practical approach.',
            author=self.author,
        )
        question.topics.add(self.topic)
        answer = Answer.objects.create(
            question=question,
            author=self.reader,
            body='Group related behavior into focused modules.',
        )

        response = self.client.get(question.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.topic.name)
        self.assertContains(response, answer.body)
        self.assertEqual(list(response.context['question'].answers.all()), [answer])

    def test_question_creation_requires_login_and_assigns_author_and_slug(self):
        create_url = reverse('qa:question-create')
        anonymous_response = self.client.get(create_url)
        self.assertRedirects(
            anonymous_response,
            f'{reverse("login")}?next={create_url}',
        )

        self.client.force_login(self.author)
        response = self.client.post(
            create_url,
            {
                'title': 'How can I test Django views?',
                'details': 'I would like practical advice.',
                'topics': [self.topic.pk],
            },
        )

        question = Question.objects.get()
        self.assertRedirects(response, question.get_absolute_url())
        self.assertEqual(question.author, self.author)
        self.assertEqual(question.slug, 'how-can-i-test-django-views')
        self.assertEqual(list(question.topics.all()), [self.topic])

    def test_question_slugs_are_unique(self):
        first = Question.objects.create(
            title='Same title',
            details='First question.',
            author=self.author,
        )
        second = Question.objects.create(
            title='Same title',
            details='Second question.',
            author=self.reader,
        )

        self.assertEqual(first.slug, 'same-title')
        self.assertEqual(second.slug, 'same-title-2')


class AnswerViewTests(TestCase):
    def setUp(self):
        self.author = User.objects.create_user(
            username='question-author',
            password='test-password',
        )
        self.answerer = User.objects.create_user(
            username='answerer',
            password='test-password',
        )
        self.question = Question.objects.create(
            title='How do I answer?',
            details='Please explain.',
            author=self.author,
        )
        self.answer_url = reverse(
            'qa:answer-create',
            kwargs={'slug': self.question.slug},
        )

    def test_answer_submission_requires_login(self):
        response = self.client.post(self.answer_url, {'body': 'A thoughtful answer.'})

        self.assertRedirects(
            response,
            f'{reverse("login")}?next={self.answer_url}',
        )
        self.assertFalse(Answer.objects.exists())

    def test_answer_form_displays_the_question(self):
        self.client.force_login(self.answerer)

        response = self.client.get(self.answer_url)

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.question.title)
        self.assertContains(response, 'Share what you know')

    def test_answer_submission_assigns_question_and_author(self):
        self.client.force_login(self.answerer)

        response = self.client.post(
            self.answer_url,
            {'body': 'A thoughtful answer.'},
        )

        answer = Answer.objects.get()
        self.assertRedirects(
            response,
            f'{self.question.get_absolute_url()}#answers',
        )
        self.assertEqual(answer.question, self.question)
        self.assertEqual(answer.author, self.answerer)
        self.assertEqual(answer.upvotes_count, 0)
        self.assertFalse(answer.is_collapsed)

    def test_each_user_can_answer_a_question_only_once(self):
        self.client.force_login(self.answerer)
        Answer.objects.create(
            question=self.question,
            author=self.answerer,
            body='The first answer.',
        )

        response = self.client.post(
            self.answer_url,
            {'body': 'A second answer.'},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'You have already answered this question.')
        self.assertEqual(Answer.objects.filter(question=self.question).count(), 1)

        with self.assertRaises(IntegrityError), transaction.atomic():
            Answer.objects.create(
                question=self.question,
                author=self.answerer,
                body='A direct duplicate.',
            )

    def test_closed_questions_do_not_accept_answers(self):
        self.question.is_closed = True
        self.question.save(update_fields=['is_closed'])
        self.client.force_login(self.answerer)

        response = self.client.get(self.answer_url)

        self.assertEqual(response.status_code, 404)
        self.assertFalse(Answer.objects.exists())
