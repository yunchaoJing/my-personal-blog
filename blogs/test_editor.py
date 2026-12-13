from io import BytesIO
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import Client, TestCase
from django.urls import reverse
from PIL import Image

from .models import BlogPost, Tag


def cover(color="green"):
    stream = BytesIO()
    Image.new("RGB", (10, 20), color).save(stream, "PNG")
    return SimpleUploadedFile("test.png", stream.getvalue(), "image/png")


class EditorTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.password = token_urlsafe(20)
        cls.author = users.create_user("writer", password=cls.password)
        cls.other = users.create_user("reader")
        cls.admin = users.create_superuser("manager", password=token_urlsafe(20))
        cls.new = reverse("blogs:post_create")
        cls.preview = reverse("blogs:preview")
        cls.fields = dict(
            title="测试标题",
            text="    indentation\n\n## 标题\n",
            category="learning",
            summary="摘要",
            tags="Python, Django，Python",
        )

    def setUp(self):
        self.client.force_login(self.author)

    def existing_post(self):
        self.client.post(self.new, self.fields)
        post = BlogPost.objects.get()
        self.edit = reverse("blogs:post_edit", args=[post.pk])
        self.detail = reverse("blogs:post_detail", args=[post.pk])
        return post

    def test_guests_need_login_and_can_read(self):
        self.existing_post()
        self.client.logout()
        for path in (self.edit, self.new, self.preview):
            self.assertRedirects(self.client.get(path), f"/accounts/login/?next={path}")
        self.assertEqual(self.client.post(self.preview, self.fields).status_code, 302)
        self.assertNotContains(self.client.get(self.detail), "Edit Article")

    def test_guest_post_cannot_create_article_or_tags(self):
        self.client.logout()
        response = self.client.post(self.new, self.fields)
        self.assertRedirects(response, f"/accounts/login/?next={self.new}")
        self.assertFalse(BlogPost.objects.exists())
        self.assertFalse(Tag.objects.exists())

    def test_guest_post_cannot_update_article_or_tags(self):
        post = self.existing_post()
        before = BlogPost.objects.values().get(pk=post.pk)
        tags = set(post.tags.all())
        self.client.logout()
        response = self.client.post(
            self.edit, dict(self.fields, text="临时测试修改", tags="临时标签")
        )
        self.assertRedirects(response, f"/accounts/login/?next={self.edit}")
        self.assertEqual(BlogPost.objects.values().get(), before)
        self.assertSetEqual(set(post.tags.all()), tags)
        self.assertSetEqual(set(Tag.objects.all()), tags)

    def test_login_failure_success_and_logout(self):
        self.client.logout()
        login = reverse("login")
        credentials = {"username": self.author.username, "password": "invalid"}
        self.assertTrue(self.client.post(login, credentials).context["form"].errors)
        credentials.update(password=self.password, next=self.new)
        self.assertRedirects(self.client.post(login, credentials), self.new)
        self.assertContains(self.client.get("/"), "New Post")
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)
        self.assertRedirects(self.client.post(reverse("logout")), "/")
        self.assertNotContains(self.client.get("/"), "New Post")

    def test_csrf_required_for_mutations_and_preview(self):
        self.existing_post()
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.author)
        for url in (
            self.new,
            self.edit,
            self.preview,
            reverse("logout"),
            reverse("login"),
        ):
            self.assertEqual(client.post(url, self.fields).status_code, 403)
        self.assertEqual(self.client.get(self.preview).status_code, 405)

    def test_create_ignores_forged_fields_and_reuses_tags(self):
        tag = Tag.objects.create(name="Python")
        response = self.client.post(
            self.new, dict(self.fields, owner=self.other.pk, date_added="2000-01-01")
        )
        post = BlogPost.objects.get()
        self.assertRedirects(response, reverse("blogs:post_detail", args=[post.pk]))
        self.assertEqual(post.owner, self.author)
        self.assertGreater(post.date_added.year, 2000)
        self.assertEqual(post.text, self.fields["text"])
        self.assertIn(tag, post.tags.all())
        self.assertEqual(Tag.objects.count(), 2)

    def test_invalid_input_retains_content_and_creates_nothing(self):
        for invalid in (
            {"category": "bad"},
            {"tags": "X" * 81},
            {"title": ""},
            {"text": "  "},
        ):
            response = self.client.post(self.new, {**self.fields, **invalid})
            self.assertTrue(response.context["form"].errors)
            self.assertContains(response, self.fields["summary"])
        self.assertFalse(BlogPost.objects.exists())
        self.assertFalse(Tag.objects.exists())

    def test_tag_names_with_punctuation_survive_editing(self):
        post = self.existing_post()
        names = ["中文，标签", "a,b", 'a"b']
        post.tags.set([Tag.objects.create(name=name) for name in names])
        tags = self.client.get(self.edit).context["form"]["tags"].value()
        self.client.post(self.edit, dict(self.fields, tags=tags))
        self.assertCountEqual(post.tags.values_list("name", flat=True), names)

    def test_edit_prefills_and_updates_one_row(self):
        post = self.existing_post()
        created = post.date_added
        self.assertContains(self.client.get(self.detail), "Edit Article")
        form = self.client.get(self.edit).context["form"]
        for field in ("title", "summary", "category", "text"):
            self.assertEqual(form[field].value(), self.fields[field])
        self.assertEqual(form["tags"].value(), "Django, Python")
        fields = dict(
            self.fields,
            title="更新",
            text="    code\n",
            owner=self.other.pk,
            date_added="2000-01-01",
            tags="",
        )
        self.assertRedirects(self.client.post(self.edit, fields), self.detail)
        post.refresh_from_db()
        self.assertEqual(BlogPost.objects.count(), 1)
        self.assertEqual(post.text, fields["text"])
        self.assertEqual(post.date_added, created)
        self.assertEqual(post.owner, self.author)
        self.assertFalse(post.tags.exists())
        self.assertContains(self.client.get(self.detail), "更新")

    def test_other_user_and_superuser_get_403(self):
        post = self.existing_post()
        for user in (self.other, self.admin):
            self.client.force_login(user)
            self.assertNotContains(self.client.get(self.detail), "Edit Article")
            self.assertEqual(self.client.get(self.edit).status_code, 403)
            self.assertEqual(
                self.client.post(
                    self.edit, dict(self.fields, text="changed")
                ).status_code,
                403,
            )
        post.refresh_from_db()
        self.assertEqual(post.text, self.fields["text"])

    def test_cover_upload_keep_replace_and_clear(self):
        with TemporaryDirectory() as directory, self.settings(MEDIA_ROOT=directory):
            self.client.post(self.new, dict(self.fields, cover_image=cover()))
            post = BlogPost.objects.get()
            url = reverse("blogs:post_edit", args=[post.pk])
            original = post.cover_image.name
            self.assertTrue(original.endswith(".png"))
            self.client.post(url, self.fields)
            post.refresh_from_db()
            self.assertEqual(post.cover_image.name, original)
            self.client.post(url, dict(self.fields, cover_image=cover("blue")))
            post.refresh_from_db()
            self.assertTrue(post.cover_image)
            self.assertNotEqual(post.cover_image.name, original)
            self.client.post(url, {**self.fields, "cover_image-clear": "on"})
            post.refresh_from_db()
            self.assertFalse(post.cover_image)

    def test_bad_uploads_are_rejected(self):
        for data in (b"not an image", bytes(5 * 1024 * 1024 + 1)):
            upload = SimpleUploadedFile("test.png", data, "image/png")
            response = self.client.post(self.new, dict(self.fields, cover_image=upload))
            self.assertIn("cover_image", response.context["form"].errors)
        self.assertFalse(BlogPost.objects.exists())

    def test_preview_is_sanitized_and_read_only(self):
        text = "## 目录\n\n### 二级\n\n**重点** $x$\n\n```python\ndef f(): pass\n```\n\n<script>bad()</script>\n\n[bad](javascript:bad)"
        data = self.client.post(self.preview, {"text": text}).json()
        self.assertTrue(data["has_math"])
        for part in (
            "<strong>重点</strong>",
            'class="article-code"',
            'class="arithmatex"',
            'href="#section-目录"',
        ):
            self.assertIn(part, data["html"])
        self.assertNotIn("<script", data["html"])
        self.assertNotIn('href="javascript:', data["html"])
        self.assertFalse(BlogPost.objects.exists())
        self.assertFalse(Tag.objects.exists())
