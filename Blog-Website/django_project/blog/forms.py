from django import forms
from django.core.validators import FileExtensionValidator

from .models import Comment, Post, TopicTag


MAX_COVER_IMAGE_SIZE = 8 * 1024 * 1024


class PostForm(forms.ModelForm):
    cover_image = forms.ImageField(
        required=False,
        validators=[
            FileExtensionValidator(allowed_extensions=['jpg', 'jpeg', 'png', 'webp']),
        ],
    )
    tags = forms.ModelMultipleChoiceField(
        queryset=TopicTag.objects.all(),
        required=False,
        widget=forms.CheckboxSelectMultiple,
        help_text='Choose any topics that fit this post.',
    )

    class Meta:
        model = Post
        fields = ['title', 'content', 'cover_image', 'tags', 'status']
        widgets = {
            'title': forms.TextInput(attrs={'placeholder': 'A clear, specific title'}),
            'content': forms.Textarea(
                attrs={'rows': 16, 'placeholder': 'Share what you learned...'}
            ),
            'status': forms.Select(),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if not self.instance.pk:
            self.initial.setdefault('status', Post.Status.DRAFT)

    def clean_cover_image(self):
        image = self.cleaned_data.get('cover_image')
        if image and image.size > MAX_COVER_IMAGE_SIZE:
            raise forms.ValidationError('Cover images must be 8 MB or smaller.')
        return image


class CommentForm(forms.ModelForm):
    class Meta:
        model = Comment
        fields = ['body']
        widgets = {
            'body': forms.Textarea(
                attrs={
                    'rows': 4,
                    'maxlength': 1000,
                    'placeholder': 'Add a thoughtful comment...',
                }
            ),
        }


class NewsletterSignupForm(forms.Form):
    email = forms.EmailField(max_length=254)
    consent = forms.BooleanField(
        required=True,
        label='I agree to receive the Fieldnotes newsletter. I can unsubscribe at any time.',
    )

    def clean_email(self):
        return self.cleaned_data['email'].strip().casefold()
