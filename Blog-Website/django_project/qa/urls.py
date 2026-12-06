from django.urls import path

from . import views


app_name = 'qa'

urlpatterns = [
    path('', views.QuestionListView.as_view(), name='question-list'),
    path('ask/', views.QuestionCreateView.as_view(), name='question-create'),
    path('<slug:slug>/', views.QuestionDetailView.as_view(), name='question-detail'),
    path(
        '<slug:slug>/answer/',
        views.AnswerCreateView.as_view(),
        name='answer-create',
    ),
]
