from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import IntegrityError, models, router, transaction
from django.utils.text import slugify


def validate_cover_size(cover):
    if cover.size > 5 * 1024 * 1024:
        raise ValidationError("封面图片大小不能超过 5 MB。")


class Tag(models.Model):
    name = models.CharField("名称", max_length=80, unique=True)
    slug = models.SlugField(
        "URL 标识",
        max_length=96,
        unique=True,
        allow_unicode=True,
        blank=True,
        editable=False,
    )

    class Meta:
        ordering = ["name"]
        verbose_name = "标签"
        verbose_name_plural = "标签"

    def __str__(self):
        return self.name

    def save(self, **kwargs):
        if self.slug:
            return super().save(**kwargs)

        database = kwargs.get("using") or router.db_for_write(type(self), instance=self)
        kwargs["using"] = database
        tags = type(self)._default_manager.using(database)
        slug_base = (slugify(self.name, allow_unicode=True) or "tag")[:80]
        suffix = 1
        while True:
            self.slug = slug_base if suffix == 1 else f"{slug_base}-{suffix}"
            try:
                with transaction.atomic(using=database):
                    return super().save(**kwargs)
            except IntegrityError:
                conflicting_slug = self.slug
                self.slug = ""
                if (
                    tags.filter(name=self.name).exists()
                    or not tags.filter(slug=conflicting_slug).exists()
                ):
                    raise
                suffix += 1


class BlogPost(models.Model):
    class Category(models.TextChoices):
        TECHNOLOGY = "technology", "技术探索"
        LEARNING = "learning", "学习笔记"
        CAMPUS = "campus", "校园生活"

    title = models.CharField("标题", max_length=200)
    text = models.TextField("正文", help_text="支持 Markdown。")
    date_added = models.DateTimeField("创建时间", auto_now_add=True)
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name="作者",
        on_delete=models.PROTECT,
        related_name="blog_posts",
    )
    summary = models.TextField("核心观点", blank=True)
    category = models.CharField("分类", max_length=10, choices=Category.choices)
    cover_image = models.ImageField(
        "封面图片",
        upload_to="blog_covers/",
        blank=True,
        validators=[validate_cover_size],
        help_text="可选，最大 5 MB。",
    )
    tags = models.ManyToManyField(
        Tag, verbose_name="标签", blank=True, related_name="posts"
    )

    class Meta:
        ordering = ["-date_added", "-pk"]
        verbose_name = "文章"
        verbose_name_plural = "文章"

    def __str__(self):
        return self.title
