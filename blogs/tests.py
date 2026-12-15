from datetime import timedelta
from io import BytesIO
from secrets import token_urlsafe
from tempfile import TemporaryDirectory

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from PIL import Image

from .models import BlogPost, Tag
from .services.markdown import render_markdown
from .services.reading_time import estimate_reading_time


class BlogPostTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.owner = get_user_model().objects.create_user(username="test-author")

    def create_post(self, category=BlogPost.Category.LEARNING):
        return BlogPost.objects.create(
            title="测试标题",
            text="## 测试标题\n\n**Markdown**",
            owner=self.owner,
            category=category,
        )

    def test_core_fields_and_optional_summary_are_persisted(self):
        before = timezone.now()
        post = self.create_post()
        post.refresh_from_db()
        self.assertEqual(post.title, "测试标题")
        self.assertEqual(post.text, "## 测试标题\n\n**Markdown**")
        self.assertEqual(post.owner, self.owner)
        self.assertGreaterEqual(post.date_added, before)
        self.assertLessEqual(post.date_added, timezone.now())
        self.assertEqual(post.summary, "")
        self.assertEqual(str(post), post.title)

    def test_fixed_categories(self):
        post = self.create_post()
        expected = {
            "technology": "技术探索",
            "learning": "学习笔记",
            "campus": "校园生活",
        }
        self.assertEqual(dict(BlogPost.Category.choices), expected)
        for value, label in expected.items():
            with self.subTest(category=value):
                post.category = value
                post.full_clean()
                self.assertEqual(post.get_category_display(), label)

        post.category = "invalid"
        with self.assertRaises(ValidationError) as error:
            post.full_clean()
        self.assertIn("category", error.exception.error_dict)

    def test_posts_are_ordered_by_creation_time_descending(self):
        older = self.create_post()
        newer = self.create_post()
        self.assertEqual(list(BlogPost.objects.all()), [newer, older])

    def test_tags_can_be_shared_across_posts(self):
        first_post = self.create_post()
        second_post = self.create_post()
        django = Tag.objects.create(name="Django")
        python = Tag.objects.create(name="Python")
        first_post.tags.add(django, python)
        second_post.tags.add(django)
        self.assertCountEqual(first_post.tags.all(), [django, python])
        self.assertCountEqual(django.posts.all(), [first_post, second_post])

    def test_cover_can_be_saved_and_oversized_cover_is_rejected(self):
        post = self.create_post()
        self.assertFalse(post.cover_image)
        image_data = BytesIO()
        Image.new("RGB", (8, 8)).save(image_data, format="PNG")

        with TemporaryDirectory() as media_root, self.settings(MEDIA_ROOT=media_root):
            post.cover_image = SimpleUploadedFile(
                "cover.png", image_data.getvalue(), "image/png"
            )
            post.full_clean()
            post.save(update_fields=["cover_image"])
            post.refresh_from_db()
            self.assertEqual(post.cover_image.name, "blog_covers/cover.png")
            with post.cover_image.open() as cover:
                self.assertEqual(cover.read(), image_data.getvalue())

        post.cover_image = SimpleUploadedFile(
            "large.png", bytes(5 * 1024 * 1024 + 1), "image/png"
        )
        with self.assertRaises(ValidationError) as error:
            post.full_clean()
        self.assertIn("cover_image", error.exception.error_dict)


class TagTests(TestCase):
    def test_slug_supports_english_chinese_and_symbols(self):
        cases = (
            ("Machine Learning", "machine-learning"),
            ("中文 标签", "中文-标签"),
            ("🐍", "tag"),
        )
        for name, expected_slug in cases:
            with self.subTest(name=name):
                tag = Tag.objects.create(name=name)
                tag.refresh_from_db()
                self.assertEqual(tag.slug, expected_slug)
                self.assertEqual(str(tag), name)

    def test_slug_collision_and_rename(self):
        Tag.objects.create(name="Django REST")
        tag = Tag.objects.create(name="django-rest")
        self.assertEqual(tag.slug, "django-rest-2")
        tag.name = "Django API"
        tag.save(update_fields=["name"])
        tag.refresh_from_db()
        self.assertEqual(tag.slug, "django-rest-2")

    def test_duplicate_name_is_rejected(self):
        Tag.objects.create(name="Python")
        with self.assertRaises(IntegrityError), transaction.atomic():
            Tag.objects.create(name="Python")


class AdminTests(TestCase):
    def test_superuser_login_and_article_change_preserve_owner_and_date(self):
        users = get_user_model()
        password = token_urlsafe(24)
        admin = users.objects.create_superuser(username="test-admin", password=password)
        author = users.objects.create_user(username="test-author")
        post = BlogPost.objects.create(
            title="原始标题",
            text="初始正文",
            owner=author,
            category=BlogPost.Category.CAMPUS,
        )
        created_at = post.date_added

        login = self.client.post(
            reverse("admin:login"),
            {
                "username": admin.username,
                "password": password,
                "next": reverse("admin:index"),
            },
        )
        self.assertRedirects(login, reverse("admin:index"))
        for model in ("blogpost", "tag"):
            self.assertEqual(
                self.client.get(reverse(f"admin:blogs_{model}_changelist")).status_code,
                200,
            )
            self.assertEqual(
                self.client.get(reverse(f"admin:blogs_{model}_add")).status_code, 200
            )

        change_url = reverse("admin:blogs_blogpost_change", args=[post.pk])
        response = self.client.post(
            change_url,
            {
                "title": "更新标题",
                "text": post.text,
                "category": post.category,
                "owner": admin.pk,
                "date_added": "2000-01-01 00:00:00",
            },
        )
        self.assertRedirects(response, reverse("admin:blogs_blogpost_changelist"))
        post.refresh_from_db()
        self.assertEqual(post.title, "更新标题")
        self.assertEqual(post.owner, author)
        self.assertEqual(post.date_added, created_at)


class PublicPagesTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.author = get_user_model().objects.create_user(username="page-test-author")

    def create_post(self, **fields):
        defaults = {
            "title": "页面测试标题",
            "text": "第一段正文。\n\n第二段正文。",
            "owner": self.author,
            "category": BlogPost.Category.TECHNOLOGY,
        }
        defaults.update(fields)
        return BlogPost.objects.create(**defaults)

    def test_home_shows_gary_and_empty_state_to_guests(self):
        response = self.client.get(reverse("blogs:home"))
        self.assertContains(response, "Hi, I'm Gary.")
        self.assertContains(response, "敬云超")
        self.assertEqual(response.content.decode("utf-8").count("敬云超"), 2)
        self.assertContains(response, "记录学习、技术探索与校园生活。")
        self.assertContains(response, "No stories yet.")
        self.assertContains(response, "这里暂时还没有文章，期待未来的每一次记录。")
        self.assertNotContains(response, "/posts/new/")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_home_reads_posts_and_links_to_details_newest_first(self):
        older = self.create_post(title="列表测试较早文章")
        newer = self.create_post(title="列表测试较新文章", summary="完整的核心观点。")
        BlogPost.objects.filter(pk=older.pk).update(
            date_added=newer.date_added - timedelta(days=1)
        )
        response = self.client.get(reverse("blogs:home"))
        self.assertEqual(list(response.context["posts"]), [newer, older])
        for post in (newer, older):
            link = reverse("blogs:post_detail", args=[post.pk])
            self.assertContains(
                response, f'<a href="{link}">{post.title}</a>', html=True
            )
        self.assertContains(response, "page-test-author")
        self.assertContains(response, "技术探索")
        self.assertContains(response, "完整的核心观点。")
        self.assertNotContains(response, "No stories yet.")

    def test_excerpt_uses_readable_markdown_text(self):
        self.create_post(text="## 标题\n\n**重点** [文档](https://example.com)")
        response = self.client.get(reverse("blogs:home"))
        self.assertContains(response, "标题 重点 文档")
        self.assertNotContains(response, "https://example.com")

    def test_home_falls_back_to_a_body_excerpt(self):
        text = "正文开头。" + "文" * 200
        self.create_post(text=text)
        response = self.client.get(reverse("blogs:home"))
        self.assertContains(response, text[:157] + "...")
        self.assertNotContains(response, text)

    def test_about_displays_projects_and_journal_topics(self):
        response = self.client.get(reverse("blogs:about"))
        for label in ("Gary", "敬云超", "关于我", "CampusGo", "校园智能出行助手", "课程项目", "自然语言", "智能手语翻译手套", "进行中", "学习记录", "技术探索", "校园生活"):
            self.assertContains(response, label)
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_post_detail_displays_full_post_and_metadata_to_guests(self):
        post = self.create_post(
            summary="详情页核心观点。",
            cover_image="blog_covers/cover.png",
        )
        post.tags.add(Tag.objects.create(name="页面测试标签"))
        response = self.client.get(reverse("blogs:post_detail", args=[post.pk]))
        for content in (
            post.title,
            "第一段正文。",
            "第二段正文。",
            post.summary,
            "核心观点",
            "页面测试标签",
            "page-test-author",
            "技术探索",
            "/media/blog_covers/cover.png",
            "返回首页",
        ):
            self.assertContains(response, content)
        self.assertContains(response, "<time datetime=")
        self.assertContains(response, "约 1 分钟阅读")
        self.assertNotContains(response, "tex-chtml.js")
        self.assertFalse(response.wsgi_request.user.is_authenticated)

    def test_detail_escapes_raw_html_and_skips_empty_optional_sections(self):
        post = self.create_post(text="<strong>原始正文</strong>\n\n保留段落。")
        response = self.client.get(reverse("blogs:post_detail", args=[post.pk]))
        self.assertContains(response, "&lt;strong&gt;原始正文&lt;/strong&gt;")
        self.assertNotContains(response, "<strong>原始正文</strong>")
        self.assertNotContains(response, 'class="article-cover"')
        self.assertNotContains(response, 'class="article-summary"')
        self.assertNotContains(response, 'class="article-toc"')

    def test_missing_post_returns_404(self):
        response = self.client.get(reverse("blogs:post_detail", args=[999_999]))
        self.assertEqual(response.status_code, 404)

    def test_detail_renders_math_and_toc_without_updating_markdown_source(self):
        source = "## 中文标题\n\n### 公式\n\n$E=mc^2$"
        post = self.create_post(text=source, summary="先读核心观点。")
        response = self.client.get(reverse("blogs:post_detail", args=[post.pk]))
        self.assertContains(response, 'href="#section-中文标题"')
        self.assertContains(response, 'id="section-中文标题"')
        self.assertContains(response, "mathjax@4.1.3/tex-chtml.js")
        self.assertContains(response, 'class="arithmatex"')
        self.assertLess(
            response.content.index(b"article-summary"),
            response.content.index(b"article-text"),
        )
        self.assertNotContains(self.client.get(reverse("blogs:home")), "tex-chtml.js")
        post.refresh_from_db()
        self.assertEqual(post.text, source)


class MarkdownTests(SimpleTestCase):
    def test_text_headings_emphasis_lists_and_quotation(self):
        source = (
            "# 一级\n\n## 二级\n\n### 三级\n\n"
            "正文 **粗体** *斜体* ~~删除线~~ `inline()`\n\n"
            "- 无序项目\n\n1. 有序项目\n\n> 一段引用"
        )
        html = render_markdown(source).html
        for fragment in (
            '<h1 id="section-一级">一级</h1>',
            '<h2 id="section-二级">二级</h2>',
            '<h3 id="section-三级">三级</h3>',
            "<p>正文",
            "<strong>粗体</strong>",
            "<em>斜体</em>",
            "<del>删除线</del>",
            "<code>inline()</code>",
            "<ul>",
            "<li>无序项目</li>",
            "<ol>",
            "<li>有序项目</li>",
            "<blockquote>",
        ):
            self.assertIn(fragment, html)

    def test_table_links_and_images(self):
        html = render_markdown(
            "| A | B |\n| :- | -: |\n| one | two |\n\n"
            "[文档](https://example.com/docs) ![示意图](/media/example.png)"
        ).html
        for fragment in (
            'class="article-table"',
            'tabindex="0"',
            '<th align="left">A</th>',
            '<td align="right">two</td>',
            'href="https://example.com/docs"',
            'alt="示意图"',
            'src="/media/example.png"',
        ):
            self.assertIn(fragment, html)

    def test_python_code_keeps_indentation_and_long_lines(self):
        long_value = "long_value" * 50
        source = f'```python\ndef hello():\n    print("{long_value}")\n```'
        html = render_markdown(source).html
        self.assertIn('<div class="article-code"><pre>', html)
        self.assertIn('<span class="k">def</span>', html)
        self.assertIn(f'def hello():\n    print("{long_value}")\n', strip_tags(html))

    def test_other_languages_use_pygments(self):
        examples = {
            "javascript": "const x = 1;",
            "html": "<p>Hello</p>",
            "css": "body { color: green; }",
            "sql": "SELECT 1;",
            "bash": "echo foo",
            "json": '{"value": 1}',
            "java": "public class Example {}",
            "c": "int main(void) { return 0; }",
            "cpp": "class Example {};",
        }
        for language, code in examples.items():
            with self.subTest(language=language):
                html = render_markdown(f"```{language}\n{code}\n```").html
                self.assertIn('class="article-code"', html)
                self.assertIn("<span class=", html)

    def test_math_escapes_latex_and_preserves_multiline_delimiters(self):
        source = r"""内联 $\frac{\alpha_1}{\beta^2}$。

$$
\begin{aligned}
a &< b \\
c &= \sum_{i=0}^n i
\end{aligned}
$$"""
        result = render_markdown(source)
        self.assertTrue(result.has_math)
        self.assertIn(
            r'<span class="arithmatex">\(\frac{\alpha_1}{\beta^2}\)</span>', result.html
        )
        self.assertIn('<div class="arithmatex">\\[\n', result.html)
        self.assertIn(r"a &amp;&lt; b \\", result.html)
        self.assertIn(r"c &amp;= \sum", result.html)

    def test_dollars_in_code_do_not_trigger_math(self):
        result = render_markdown('`$E=mc^2$`\n\n```bash\necho "$$E=mc^2$$"\n```')
        self.assertFalse(result.has_math)
        self.assertIn("<code>$E=mc^2$</code>", result.html)
        self.assertIn('echo "$$E=mc^2$$"', strip_tags(result.html))

    def test_toc_matches_chinese_duplicate_headings_and_h3_children(self):
        article = render_markdown("# 不进目录\n\n## 一级\n\n### 子标题\n\n## 一级")
        first, second = article.sections
        self.assertEqual(first.title, "一级")
        self.assertEqual(first.children[0].title, "子标题")
        ids = [first.id, first.children[0].id, second.id]
        self.assertEqual(len(set(ids)), 3)
        for heading in ids:
            self.assertIn(f'id="{heading}"', article.html)
        self.assertEqual(first.id, "section-一级")

    def test_toc_hidden_without_two_eligible_headings(self):
        for text in ("正文", "# 正文标题", "## 单个标题", "# H1\n\n## H2"):
            self.assertEqual(render_markdown(text).sections, ())

    def test_unsafe_html_and_urls_cannot_become_active(self):
        html = render_markdown(
            "<script>alert(1)</script>\n\n"
            '<img src="/example" onerror="alert(1)">\n\n'
            '<svg onload="alert(1)"></svg>\n\n'
            "[JS](javascript:alert%281%29) [encoded](java&#x73;cript:alert%281%29) "
            "![unsafe](data:image/svg+xml;base64,eA==)\n\n"
            "[safe](https://example.com)\n\n"
            "```html\n<script>& <code></script>\n```"
        ).html
        for active in (
            "<script",
            "<svg",
            '<img src="/example"',
            'href="javascript:',
            'src="data:',
        ):
            self.assertNotIn(active, html)
        self.assertIn('href="https://example.com"', html)
        self.assertIn(
            "&lt;script&gt;&amp; &lt;code&gt;&lt;/script&gt;", strip_tags(html)
        )


class ReadingTimeTests(SimpleTestCase):
    def test_short_and_empty_articles_have_one_minute_minimum(self):
        for text in ("", "一句话。", "One short sentence."):
            self.assertEqual(estimate_reading_time(text), 1)

    def test_chinese_english_and_mixed_round_up(self):
        self.assertEqual(estimate_reading_time("学" * 801), 3)
        self.assertEqual(estimate_reading_time("word " * 461), 3)
        self.assertEqual(estimate_reading_time("学" * 200 + " word" * 116), 2)

    def test_reading_time_counts_code_and_skips_markdown_syntax_and_link_destinations(
        self,
    ):
        source = (
            "**word** " * 120 + " [link](https://example.com/" + "path/" * 300 + ")"
        )
        self.assertEqual(render_markdown(source).reading_minutes, 1)
        source += "\n\n```text\n" + "token " * 101 + "\n```"
        self.assertEqual(render_markdown(source).reading_minutes, 2)


class EditorPermissionTests(TestCase):

    @classmethod
    def setUpTestData(cls):
        users = get_user_model()

        cls.author = users.objects.create_user(
            username="permission-author"
        )

        cls.other = users.objects.create_user(
            username="permission-other"
        )

    def create_post(self):
        return BlogPost.objects.create(
            title="权限测试原始标题",
            text="原始正文",
            owner=self.author,
            category=BlogPost.Category.LEARNING,
        )

    def valid_post_data(self, title, forged_owner=None):
        data = {
            "title": title,
            "summary": "测试核心观点",
            "category": BlogPost.Category.LEARNING,
            "text": "## 测试正文\n\n内容正常。",
        }

        if forged_owner is not None:
            data["owner"] = forged_owner.pk

        return data

    def test_guest_cannot_create_or_edit_posts(self):
        post = self.create_post()
        original_count = BlogPost.objects.count()

        create_url = reverse("blogs:post_create")
        edit_url = reverse("blogs:post_edit", args=[post.pk])

        self.assertEqual(self.client.get(create_url).status_code, 302)
        self.assertEqual(self.client.post(create_url, {}).status_code, 302)

        self.assertEqual(self.client.get(edit_url).status_code, 302)
        self.assertEqual(self.client.post(edit_url, {}).status_code, 302)

        self.assertEqual(BlogPost.objects.count(), original_count)

        post.refresh_from_db()
        self.assertEqual(post.title, "权限测试原始标题")

    def test_authenticated_user_can_create_post_and_cannot_forge_owner(self):
        self.client.force_login(self.author)

        response = self.client.get(reverse("blogs:post_create"))
        self.assertEqual(response.status_code, 200)

        response = self.client.post(
            reverse("blogs:post_create"),
            self.valid_post_data(
                "权限测试新文章",
                forged_owner=self.other,
            ),
        )

        self.assertEqual(response.status_code, 302)

        post = BlogPost.objects.get(title="权限测试新文章")

        self.assertEqual(post.owner_id, self.author.pk)

    def test_author_can_edit_own_post_without_changing_owner(self):
        post = self.create_post()

        self.client.force_login(self.author)

        edit_url = reverse("blogs:post_edit", args=[post.pk])

        self.assertEqual(self.client.get(edit_url).status_code, 200)

        response = self.client.post(
            edit_url,
            self.valid_post_data(
                "修改后的文章标题",
                forged_owner=self.other,
            ),
        )

        self.assertEqual(response.status_code, 302)

        post.refresh_from_db()

        self.assertEqual(post.title, "修改后的文章标题")
        self.assertEqual(post.owner_id, self.author.pk)

    def test_other_user_cannot_edit_another_users_post(self):
        post = self.create_post()

        self.client.force_login(self.other)

        edit_url = reverse("blogs:post_edit", args=[post.pk])

        self.assertEqual(self.client.get(edit_url).status_code, 403)

        response = self.client.post(
            edit_url,
            self.valid_post_data("越权修改"),
        )

        self.assertEqual(response.status_code, 403)

        post.refresh_from_db()

        self.assertEqual(post.title, "权限测试原始标题")
        self.assertEqual(post.owner_id, self.author.pk)

    def test_preview_requires_authenticated_post_request(self):
        preview_url = reverse("blogs:preview")

        response = self.client.post(
            preview_url,
            {"text": "测试正文"},
        )

        self.assertEqual(response.status_code, 302)

        self.client.force_login(self.author)

        self.assertEqual(
            self.client.get(preview_url).status_code,
            405,
        )

        response = self.client.post(
            preview_url,
            {"text": "## 测试正文"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response["Content-Type"].split(";")[0],
            "application/json",
        )