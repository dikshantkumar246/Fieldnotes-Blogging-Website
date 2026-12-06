from django.urls import path
from . import views


urlpatterns = [
    path('', views.PostListView.as_view(), name='blog-home'),
    path('user/<str:username>/', views.UserPostListView.as_view(), name='user-posts'),
    path('followed-authors/', views.FollowedAuthorsView.as_view(), name='followed-authors'),
    path('user/<str:username>/follow/', views.toggle_follow, name='author-follow'),
    path('topic/<slug:slug>/', views.TopicPostListView.as_view(), name='topic-posts'),
    path('bookmarks/', views.BookmarkListView.as_view(), name='bookmarks'),
    path('dashboard/', views.AuthorDashboardView.as_view(), name='author-dashboard'),
    path('newsletter/', views.NewsletterSignupView.as_view(), name='newsletter'),
    path('newsletter/confirm/<str:token>/', views.newsletter_confirm, name='newsletter-confirm'),
    path('newsletter/unsubscribe/<str:token>/', views.newsletter_unsubscribe, name='newsletter-unsubscribe'),
    path('post/new/', views.PostCreateView.as_view(), name='post-create'),
    path('post/<int:pk>/', views.PostDetailView.as_view(), name='post-detail'),
    path('post/<int:pk>/update/', views.PostUpdateView.as_view(), name='post-update'),
    path('post/<int:pk>/delete/', views.PostDeleteView.as_view(), name='post-delete'),
    path('post/<int:pk>/comment/', views.create_comment, name='post-comment'),
    path('post/<int:pk>/bookmark/', views.toggle_bookmark, name='post-bookmark'),
    path('about/', views.about, name='blog-about'),
]
