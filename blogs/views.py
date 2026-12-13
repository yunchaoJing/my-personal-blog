from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.views.decorators.http import require_POST

from .forms import BlogPostForm
from .models import BlogPost
from .services.markdown import render_markdown


def home(request):
    posts = BlogPost.objects.select_related("owner")
    for post in posts:
        if not post.summary.strip():
            post.excerpt = render_markdown(post.text).plain_text
    return render(request, "blogs/home.html", {"posts": posts})


def about(request):
    return render(request, "blogs/about.html")


def post_detail(request, post_id):
    posts = BlogPost.objects.select_related("owner").prefetch_related("tags")
    post = get_object_or_404(posts, pk=post_id)
    return render(
        request,
        "blogs/post_detail.html",
        {"post": post, "article": render_markdown(post.text)},
    )


@login_required
def post_create(request):
    return editor(request, BlogPost(owner=request.user))


@login_required
def post_edit(request, post_id):
    post = get_object_or_404(BlogPost, pk=post_id)
    if post.owner_id != request.user.pk:
        raise PermissionDenied
    return editor(request, post)


def editor(request, post):
    if request.method == "POST":
        form = BlogPostForm(request.POST, request.FILES, instance=post)
        if form.is_valid():
            saved = form.save_post()
            return redirect("blogs:post_detail", post_id=saved.pk)
    else:
        form = BlogPostForm(instance=post)
    return render(request, "blogs/editor.html", {"form": form, "post": post})


@login_required
@require_POST
def preview(request):
    article = render_markdown(request.POST.get("text", ""))
    html = render_to_string("blogs/article_body.html", {"article": article})
    return JsonResponse(
        {"html": html, "has_math": article.has_math, "minutes": article.reading_minutes}
    )
