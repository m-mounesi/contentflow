from pathlib import PurePath
from uuid import uuid4

from django.db import models
from django.utils import timezone


def article_featured_image_path(instance, filename):
    extension = PurePath(filename).suffix.lower()
    if extension == '.jpeg':
        extension = '.jpg'
    return f'articles/featured/{timezone.now():%Y/%m}/{uuid4().hex}{extension}'


class Category(models.Model):
    name = models.CharField(max_length=100, unique=True)
    slug = models.SlugField(max_length=120, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "categories"

    def __str__(self):
        return self.name


class Article(models.Model):
    class Status(models.TextChoices):
        DRAFT = "draft", "Draft"
        PUBLISHED = "published", "Published"

    title = models.CharField(max_length=200)
    slug = models.SlugField(max_length=220, unique=True)
    body = models.TextField()
    featured_image = models.ImageField(
        upload_to=article_featured_image_path,
        blank=True,
        default='',
    )
    featured_image_alt = models.CharField(max_length=255, blank=True, default='')

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="articles",
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT,
    )

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    published_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    class Meta:
        ordering = ["-created_at"]

    def save(self, *args, **kwargs):
        update_fields = kwargs.get("update_fields")

        # A partial save that does not include either field must not change
        # publication metadata based on unsaved in-memory status changes.
        should_sync_publication = (
            update_fields is None
            or "status" in update_fields
            or "published_at" in update_fields
        )

        if should_sync_publication:
            previous_published_at = self.published_at

            if self.status == self.Status.PUBLISHED:
                if self.published_at is None:
                    self.published_at = timezone.now()
            else:
                self.published_at = None

            if (
                update_fields is not None
                and self.published_at != previous_published_at
            ):
                kwargs["update_fields"] = set(update_fields) | {"published_at"}

        super().save(*args, **kwargs)

    def __str__(self):
        return self.title
