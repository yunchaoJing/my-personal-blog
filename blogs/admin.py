from django.contrib import admin

from .models import BlogPost, Tag


@admin.register(BlogPost)
class BlogPostAdmin(admin.ModelAdmin):
    list_display = ("title", "owner", "category", "date_added")
    list_filter = ("category", "date_added", "tags")
    list_select_related = ("owner",)
    search_fields = ("title", "text", "owner__username")
    filter_horizontal = ("tags",)
    readonly_fields = ("date_added",)
    fieldsets = (
        (None, {"fields": ("title", "summary", "text")}),
        (
            "文章信息",
            {"fields": ("category", "tags", "cover_image", "owner", "date_added")},
        ),
    )

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        initial.setdefault("owner", request.user.pk)
        return initial

    def get_readonly_fields(self, request, obj=None):
        return (*self.readonly_fields, "owner") if obj else self.readonly_fields


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ("name", "slug")
    search_fields = ("name", "slug")
    ordering = ("name",)
    readonly_fields = ("slug",)
