from pathlib import PurePath

from django import forms
from django.contrib import admin
from django.core.exceptions import ValidationError
from django.utils.html import format_html
from PIL import Image, UnidentifiedImageError

from .models import Article, Category


class FeaturedImageFormField(forms.ImageField):
    def to_python(self, data):
        if data is not None and data.size > 5 * 1024 * 1024:
            raise ValidationError('Image must be no larger than 5 MiB.')
        upload = super().to_python(data)
        if upload is None:
            return upload
        try:
            with Image.open(upload) as image:
                extensions = {'JPEG': {'.jpg', '.jpeg'}, 'PNG': {'.png'}, 'WEBP': {'.webp'}}
                if image.format not in extensions:
                    raise ValidationError('Use a JPEG, PNG or WebP image.')
                if PurePath(upload.name).suffix.lower() not in extensions[image.format]:
                    raise ValidationError('The filename extension must match the image format.')
                if max(image.size) > 4096:
                    raise ValidationError('Image dimensions must not exceed 4096 pixels per side.')
                if getattr(image, 'is_animated', False):
                    raise ValidationError('Animated images are not supported.')
                image.load()
        except (OSError, ValueError, UnidentifiedImageError, Image.DecompressionBombError) as exc:
            raise ValidationError('Upload a valid, complete image.') from exc
        finally:
            upload.seek(0)
        return upload


class ArticleAdminForm(forms.ModelForm):
    featured_image = FeaturedImageFormField(
        required=False,
        widget=forms.ClearableFileInput(attrs={'accept': 'image/jpeg,image/png,image/webp'}),
        help_text='JPEG, PNG or WebP, up to 5 MiB and 4096 × 4096 pixels. '
                  'Recommended size 1600 × 1000. Review alternative text when replacing an image.',
    )

    class Meta:
        model = Article
        fields = '__all__'
        help_texts = {
            'featured_image_alt': 'Describe meaningful images. Leave empty for decorative images.',
        }

    def clean(self):
        cleaned = super().clean()
        if cleaned.get('featured_image') is False:
            cleaned['featured_image_alt'] = ''
        return cleaned


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display= ("name", "slug", "created_at")
    search_fields= ("name",)
    prepopulated_fields= {"slug": ("name",)}

@admin.register(Article)
class ArticleAdmin(admin.ModelAdmin):
    form = ArticleAdminForm
    readonly_fields = ('featured_image_preview',)
    fields = (
        'title', 'slug', 'category', 'featured_image_preview',
        'featured_image', 'featured_image_alt', 'body', 'status', 'published_at',
    )

    @admin.display(description='Current featured image')
    def featured_image_preview(self, obj):
        if not obj or not obj.featured_image:
            return 'No featured image.'
        image = obj.featured_image
        try:
            if not image.storage.exists(image.name):
                return 'The image file is unavailable.'
            return format_html(
                '<img src="{}" alt="{}" style="max-width:320px;width:100%;height:auto">',
                image.url, obj.featured_image_alt,
            )
        except (OSError, ValueError):
            return 'The image file is unavailable.'

    list_display = (
        "title",
        "category",
        "status",
        "created_at",
        "published_at",
        "updated_at",
    )

    list_filter = (
        "status",
        "category",
        "created_at",
        "published_at",
    )

    search_fields = ("title", "body")
    prepopulated_fields = {"slug": ("title",)}
    date_hierarchy = "created_at"
    list_per_page = 20
