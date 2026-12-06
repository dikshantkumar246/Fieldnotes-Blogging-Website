from django import forms

from blog.models import TopicTag

from .models import Answer, Question


class QuestionForm(forms.ModelForm):
    topics = forms.ModelMultipleChoiceField(
        queryset=TopicTag.objects.order_by('name'),
        required=False,
        widget=forms.CheckboxSelectMultiple,
    )

    class Meta:
        model = Question
        fields = ['title', 'details', 'topics']
        widgets = {
            'title': forms.TextInput(
                attrs={'placeholder': 'What would you like to know?'}
            ),
            'details': forms.Textarea(
                attrs={
                    'rows': 8,
                    'placeholder': 'Add context and details to help others answer.',
                }
            ),
        }


class AnswerForm(forms.ModelForm):
    class Meta:
        model = Answer
        fields = ['body']
        widgets = {
            'body': forms.Textarea(
                attrs={
                    'rows': 7,
                    'placeholder': 'Share a clear, helpful answer...',
                }
            ),
        }

    def __init__(self, *args, question, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.question = question
        self.user = user

    def clean(self):
        cleaned_data = super().clean()
        if Answer.objects.filter(
            question=self.question,
            author=self.user,
        ).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(
                'You have already answered this question.'
            )
        return cleaned_data
