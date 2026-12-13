import csv
from uuid import uuid4

from django import forms
from django.core.exceptions import ValidationError
from django.db import transaction

from .models import BlogPost, Tag, validate_cover_size


class CoverField(forms.ImageField):
    def to_python(self, data):
        if data:
            validate_cover_size(data)
        upload = super().to_python(data)
        if upload:
            extensions = {"JPEG": "jpg", "PNG": "png", "WEBP": "webp", "GIF": "gif"}
            extension = extensions.get(upload.image.format)
            if not extension:
                raise ValidationError("请上传 JPEG、PNG、WebP 或 GIF 图片。")
            upload.name = f"{uuid4().hex}.{extension}"
        return upload


class BlogPostForm(forms.ModelForm):
    tags = forms.CharField(
        label="标签",
        required=False,
        widget=forms.TextInput(attrs={"placeholder": "Python, Django, AI"}),
    )
    cover_image = CoverField(label="封面图片", required=False)
    text = forms.CharField(
        label="Markdown 正文",
        strip=False,
        widget=forms.Textarea(
            attrs={"spellcheck": "false", "placeholder": "从这里开始写作…"}
        ),
    )

    class Meta:
        model = BlogPost
        # Tag names are resolved only after the entire form passes validation.
        fields = ("title", "summary", "category", "cover_image", "text")
        widgets = {"summary": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.instance.pk:
            names = self.instance.tags.values_list("name", flat=True)
            self.initial["tags"] = ", ".join(
                (
                    '"' + name.replace('"', '""') + '"'
                    if any(c in name for c in ',，"')
                    else name
                )
                for name in names
            )

    def clean_tags(self):
        raw = self.cleaned_data["tags"]
        if not raw:
            return []
        try:
            # Preserve full-width commas inside quoted names from Admin.
            pieces = raw.split('"')
            for index in range(0, len(pieces), 2):
                pieces[index] = pieces[index].replace("，", ",")
            names = next(
                csv.reader(['"'.join(pieces)], skipinitialspace=True, strict=True)
            )
        except csv.Error:
            raise ValidationError("请用逗号分隔标签，并检查引号。")
        names = list(dict.fromkeys(name.strip() for name in names if name.strip()))
        if any(len(name) > 80 for name in names):
            raise ValidationError("每个标签最多 80 个字符。")
        return names

    def clean_text(self):
        text = self.cleaned_data["text"]
        if not text.strip():
            raise ValidationError("请输入正文。")
        return text.replace("\r\n", "\n")

    @transaction.atomic
    def save_post(self):
        post = self.save()
        tags = [
            Tag.objects.get_or_create(name=name)[0]
            for name in self.cleaned_data["tags"]
        ]
        post.tags.set(tags)
        return post
