from django.urls import path

from . import views


app_name = "blogs"

urlpatterns = [
    path("", views.home, name="home"),
    path("about/", views.about, name="about"),
    path("posts/new/", views.post_create, name="post_create"),
    path("posts/<int:post_id>/edit/", views.post_edit, name="post_edit"),
    path("editor/preview/", views.preview, name="preview"),
    path("posts/<int:post_id>/", views.post_detail, name="post_detail"),
]
