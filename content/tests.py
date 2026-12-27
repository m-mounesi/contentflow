from datetime import datetime, timedelta

from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import SimpleTestCase, TestCase
from django.urls import reverse
from django.utils import timezone
from django.utils.dateformat import format as date_format

from .models import Article, Category
from .templatetags.article_formatting import _safe_link_target, render_article_body


class ArticleDirectionTests(SimpleTestCase):
    def test_paragraphs_and_quotes_choose_direction_independently(self):
        rendered = str(render_article_body(
            "English with فارسی.\n\nمتن فارسی با English.\n\n> نقل قول فارسی."
        ))
        self.assertIn('<p dir="auto">English with فارسی.</p>', rendered)
        self.assertIn('<p dir="auto">متن فارسی با English.</p>', rendered)
        self.assertIn('<blockquote><p dir="auto">نقل قول فارسی.</p></blockquote>', rendered)


class CategoryModelTests(TestCase):
    def test_category_str_returns_name(self):
        category = Category.objects.create(
            name="Technology",
            slug="technology",
        )

        self.assertEqual(str(category), "Technology")

    def test_category_name_must_be_unique(self):
        Category.objects.create(
            name="Technology",
            slug="technology",
        )

        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(
                    name="Technology",
                    slug="tech",
                )

    def test_category_slug_must_be_unique(self):
        Category.objects.create(
            name="Technology",
            slug="technology",
        )
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                Category.objects.create(
                    name="Tech",
                    slug="technology",
                )

    def test_category_cannot_be_deleted_when_it_has_articles(self):
        category= Category.objects.create(
                    name="Technology",
                    slug="technology",
                )
        
        defaults = {
                    "title": "Test Article",
                    "slug": "test-article",
                    "body": "Article content.",
                    "category": category,
                }
        Article.objects.create(**defaults)

        with self.assertRaises(ProtectedError):
            category.delete()
        

class ArticleModelsTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name="Technology",
            slug="technology",
        )

    def create_article(self, **kwargs):
        defaults = {
            "title": "Test Article",
            "slug": "test-article",
            "body": "Article content.",
            "category": self.category,
        }
        defaults.update(kwargs)
        return Article.objects.create(**defaults)

    def test_article_str_returns_title(self):
        article = self.create_article(title="Django Basics")
        self.assertEqual(str(article), "Django Basics")

    def test_article_defaults_to_draft(self):
        article = self.create_article()
        self.assertEqual(article.status, Article.Status.DRAFT)
        self.assertIsNone(article.published_at)

    def test_article_slug_must_be_unique(self):
        self.create_article(slug="same-slug")

        with self.assertRaises(IntegrityError), transaction.atomic():
            self.create_article(title="Second Article", slug="same-slug")

    def test_publishing_article_sets_published_at(self):
        article = self.create_article()
        self.assertIsNone(article.published_at)

        article.status = Article.Status.PUBLISHED
        article.save()

        self.assertIsNotNone(article.published_at)

    def test_publishing_with_update_fields_persists_published_at(self):
        article = self.create_article()
        article.status = Article.Status.PUBLISHED
        article.save(update_fields=["status"])

        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.PUBLISHED)
        self.assertIsNotNone(article.published_at)

    def test_editing_published_article_preserves_published_at(self):
        article = self.create_article(status=Article.Status.PUBLISHED)
        original_published_at = article.published_at

        article.title = "Updated Title"
        article.save()

        self.assertEqual(article.published_at, original_published_at)

    def test_partial_save_without_status_does_not_persist_unsaved_status(self):
        article = self.create_article()
        article.status = Article.Status.PUBLISHED
        article.title = "Updated Title"
        article.save(update_fields=["title"])

        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.DRAFT)
        self.assertIsNone(article.published_at)

    def test_unpublishing_clears_published_at(self):
        article = self.create_article(status=Article.Status.PUBLISHED)
        self.assertIsNotNone(article.published_at)

        article.status = Article.Status.DRAFT
        article.save(update_fields=["status"])

        article.refresh_from_db()
        self.assertEqual(article.status, Article.Status.DRAFT)
        self.assertIsNone(article.published_at)

    def test_republishing_sets_a_new_published_at(self):
        article = self.create_article(status=Article.Status.PUBLISHED)
        first_published_at = article.published_at

        article.status = Article.Status.DRAFT
        article.save(update_fields=["status"])
        article.refresh_from_db()
        self.assertIsNone(article.published_at)

        article.status = Article.Status.PUBLISHED
        article.save(update_fields=["status"])
        article.refresh_from_db()

        self.assertIsNotNone(article.published_at)
        self.assertGreaterEqual(article.published_at, first_published_at)


class ArticleViewTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(
            name="Technology",
            slug="technology",
        )

        self.published_article = Article.objects.create(
            title="Django Basics",
            slug="django-basics",
            body="Introduction to Django.",
            category=self.category,
            status=Article.Status.PUBLISHED,
        )

        self.draft_article = Article.objects.create(
            title="Draft Article",
            slug="draft-article",
            body="This is a draft.",
            category=self.category,
            status=Article.Status.DRAFT,
        )

    def test_home_shows_three_most_recent_published_articles(self):
        now = timezone.now()
        self.published_article.published_at = now - timedelta(days=2)
        self.published_article.save(update_fields=["published_at"])

        older_article = Article.objects.create(
            title="Older Article",
            slug="older-article",
            body="Older published content.",
            category=self.category,
            status=Article.Status.PUBLISHED,
            published_at=now - timedelta(days=3),
        )
        second_article = Article.objects.create(
            title="Second Article",
            slug="second-article",
            body="Second published content.",
            category=self.category,
            status=Article.Status.PUBLISHED,
            published_at=now - timedelta(days=1),
        )
        newest_article = Article.objects.create(
            title="Newest Article",
            slug="newest-article",
            body="Newest published content.",
            category=self.category,
            status=Article.Status.PUBLISHED,
            published_at=now - timedelta(hours=1),
        )

        response = self.client.get(reverse("content:home"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(reverse("content:home"), "/")
        self.assertEqual(
            [article.title for article in response.context["articles"]],
            ["Newest Article", "Second Article", "Django Basics"],
        )
        self.assertContains(response, self.category.name)
        self.assertContains(
            response,
            date_format(newest_article.published_at, "M j, Y"),
        )
        for article in (newest_article, second_article, self.published_article):
            self.assertContains(response, article.title)
            self.assertContains(
                response,
                reverse("content:article_detail", kwargs={"slug": article.slug}),
            )
        self.assertNotContains(response, older_article.title)
        self.assertNotContains(response, self.draft_article.title)

    def test_home_shows_empty_state_when_no_articles_are_published(self):
        Article.objects.all().delete()

        response = self.client.get(reverse("content:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "هنوز هیچ مقاله‌ای منتشر نشده است.")
        self.assertEqual(list(response.context["articles"]), [])

    def test_home_shows_categories(self):
        Category.objects.create(name="Python", slug="python")
        Category.objects.create(name="Design", slug="design")

        response = self.client.get(reverse("content:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Python")
        self.assertContains(response, "Design")
        self.assertContains(response, "دسته‌بندی‌ها")

    def test_home_shows_empty_categories_state(self):
        Article.objects.all().delete()
        Category.objects.all().delete()

        response = self.client.get(reverse("content:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "هنوز دسته‌بندی‌ای اضافه نشده است.")

    def test_article_list_shows_published_articles(self):
        response = self.client.get(reverse("content:article_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(reverse("content:article_list"), "/articles/")
        self.assertTemplateUsed(response, "pages/article_list.html")
        self.assertContains(response, "Django Basics")
        self.assertNotContains(response, "Draft Article")

    def test_article_list_shows_empty_state_and_home_link(self):
        Article.objects.all().delete()

        response = self.client.get(reverse("content:article_list"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "هنوز هیچ مقاله‌ای منتشر نشده است.")
        self.assertContains(response, "در حال حاضر مقاله‌ی منتشرشده‌ای برای نمایش وجود ندارد.")
        self.assertContains(response, reverse("content:home"))

    def test_article_list_pagination(self):
        Article.objects.all().delete()

        Article.objects.bulk_create(
            [
                Article(
                    title=f"Article {i}",
                    slug=f"article-{i}",
                    body="Test body",
                    category=self.category,
                    status=Article.Status.PUBLISHED,
                )
                for i in range(12)
            ]
        )

        response = self.client.get(reverse("content:article_list"))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["page_obj"]), 10)
        self.assertTrue(response.context["page_obj"].has_next())

        response = self.client.get(reverse("content:article_list"), {"page": 2})

        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.context["page_obj"]), 2)
        self.assertFalse(response.context["page_obj"].has_next())

    def test_article_detail_shows_published_article(self):
        response = self.client.get(
            reverse("content:article_detail", kwargs={"slug": "django-basics"})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Django Basics")
        self.assertContains(response, "Introduction to Django.")
        self.assertContains(
            response,
            reverse(
                "content:category_detail",
                kwargs={"slug": self.category.slug},
            ),
        )

    def test_article_detail_renders_formatted_and_safe_content(self):
        self.published_article.body = (
            "# Django Basics\n\n"
            "A **bold** paragraph with `inline()` and "
            "[a safe link](https://example.com).\n\n"
            "## Sections\n\n"
            "- **First** item\n"
            "- Second item\n\n"
            "۱. One\n"
            "۲. Two\n\n"
            "```text\n"
            "<script>alert(1)</script>\n"
            "``\n\n"
            "Raw HTML: <script>alert(2)</script>\n\n"
            "Unsafe: [link](javascript:alert)"
        )
        self.published_article.save(update_fields=["body"])

        response = self.client.get(
            reverse("content:article_detail", kwargs={"slug": "django-basics"})
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            '<p dir="auto">A <strong>bold</strong> paragraph with <code>inline()</code> and '
            '<a href="https://example.com">a safe link</a>.</p>',
            html=True,
        )
        self.assertContains(response, "<h2>Sections</h2>", html=True)
        self.assertContains(
            response,
            "<ul><li><strong>First</strong> item</li><li>Second item</li></ul>",
            html=True,
        )
        self.assertContains(response, "<ol><li>One</li><li>Two</li></ol>", html=True)
        self.assertContains(
            response,
            "<pre><code>&lt;script&gt;alert(1)&lt;/script&gt;</code></pre>",
            html=True,
        )
        self.assertContains(
            response,
            '<p dir="auto">Raw HTML: &lt;script&gt;alert(2)&lt;/script&gt;</p>',
            html=True,
        )
        self.assertNotContains(response, "<h2>Django Basics</h2>", html=True)
        self.assertNotContains(response, 'href="javascript:alert"')

    def test_safe_link_target_allows_supported_urls(self):
        targets = (
            "http://example.com/articles/",
            "https://example.com/articles/",
            "mailto:reader@example.com",
            "articles/example/",
            "../articles/example/",
            "#article-heading",
        )

        for target in targets:
            with self.subTest(target=target):
                self.assertEqual(_safe_link_target(target), target)
                self.assertIn(
                    f'<a href="{target}">label</a>',
                    str(render_article_body(f"[label]({target})")),
                )

    def test_safe_link_target_rejects_normalization_and_unsafe_schemes(self):
        targets = (
            r"\\evil.example",
            r"/\evil.example",
            r"\/evil.example",
            r"//\evil.example",
            r"//evil.example",
            r"///evil.example",
            " //evil.example",
            "\t//evil.example",
            "\njavascript:alert(1)",
            "\x00javascript:alert(1)",
            "java\nscript:alert(1)",
            "java\tscript:alert(1)",
            "java\x00script:alert(1)",
            "\x01//evil.example",
            " javascript:alert(1)",
            "javascript:alert(1)",
            "JaVaScRiPt:alert(1)",
            "data:text/html,alert(1)",
            "vbscript:alert(1)",
        )

        for target in targets:
            with self.subTest(target=repr(target)):
                self.assertIsNone(_safe_link_target(target))

    def test_rejected_article_links_render_as_non_clickable_text(self):
        targets = (
            r"\\evil.example",
            r"/\evil.example",
            r"\/evil.example",
            "//evil.example",
            "javascript:alert(1)",
            "data:text/html,alert(1)",
            "vbscript:alert(1)",
            "\x01javascript:alert(1)",
            "java\x01script:alert(1)",
        )
        markdown = "\n\n".join(
            f"[blocked-{index}]({target})"
            for index, target in enumerate(targets)
        )

        rendered = str(render_article_body(markdown))

        self.assertNotIn("<a ", rendered)
        for index in range(len(targets)):
            self.assertIn(f"blocked-{index}", rendered)

    def test_article_dates_are_consistent_and_hide_same_day_updates(self):
        published_at = timezone.make_aware(datetime(2024, 1, 2, 12, 0))
        Article.objects.filter(pk=self.published_article.pk).update(
            published_at=published_at,
            updated_at=published_at + timedelta(hours=1),
        )
        detail_url = reverse(
            "content:article_detail",
            kwargs={"slug": self.published_article.slug},
        )
        archive_url = reverse("content:article_list")

        detail_response = self.client.get(detail_url)
        archive_response = self.client.get(archive_url)

        self.assertContains(detail_response, "Jan 2, 2024")
        self.assertNotContains(detail_response, "January 2, 2024")
        self.assertNotContains(detail_response, "به‌روزرسانی")
        self.assertContains(archive_response, "Jan 2, 2024")

        Article.objects.filter(pk=self.published_article.pk).update(
            updated_at=published_at + timedelta(days=1),
        )
        updated_response = self.client.get(detail_url)
        self.assertContains(updated_response, "به‌روزرسانی Jan 3, 2024")

    def test_article_excerpts_do_not_show_markdown_markers(self):
        self.published_article.body = (
            "# Django Basics\n\n## Main heading\n\nReadable article text."
        )
        self.published_article.save(update_fields=["body"])

        response = self.client.get(reverse("content:article_list"))

        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, "# Django Basics")
        self.assertNotContains(response, "## Main heading")
        self.assertContains(response, "Main heading")
        self.assertContains(response, "Readable article text.")

    def test_draft_article_detail_returns_404(self):
        response = self.client.get(
            reverse("content:article_detail", kwargs={"slug": "draft-article"})
        )

        self.assertEqual(response.status_code, 404)

    def test_missing_article_returns_404(self):
        response = self.client.get(
            reverse("content:article_detail", kwargs={"slug": "does-not-exist"})
        )

        self.assertEqual(response.status_code, 404)

    def test_category_detail_shows_published_articles_from_that_category(self):
        response = self.client.get(
            reverse("content:category_detail", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, self.published_article.title)
        self.assertContains(response, "1 مقاله در این دسته‌بندی منتشر شده است.")
        self.assertContains(
            response,
            f"مقالات منتشرشده در دسته‌بندی {self.category.name} در ContentFlow.",
        )

    def test_category_detail_does_not_show_draft_articles(self):
        response = self.client.get(
            reverse("content:category_detail", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, self.draft_article.title)

    def test_category_detail_does_not_show_articles_from_other_categories(self):
        other_category = Category.objects.create(
            name="Python",
            slug="python",
        )
        now = timezone.now()
        other_article = Article.objects.create(
            title="third Article",
            slug="third-article",
            body="third published content.",
            category=other_category,
            status=Article.Status.PUBLISHED,
            published_at=now - timedelta(days=1),
        )
        response = self.client.get(
            reverse("content:category_detail", kwargs={"slug": self.category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotContains(response, other_article.title)

    def test_missing_category_returns_404(self):
        response = self.client.get(
            reverse("content:category_detail", kwargs={"slug": "does-not-exist"})
        )

        self.assertEqual(response.status_code, 404)

    def test_category_returns_200_with_no_articles(self):
        empty_category = Category.objects.create(
            name="Empty-cat",
            slug="empty-cat",
        )
        response = self.client.get(
            reverse("content:category_detail", kwargs={"slug": empty_category.slug})
        )
        self.assertEqual(response.status_code, 200)
        self.assertContains(
            response,
            f"هنوز مقاله‌ای در دسته‌ی {empty_category.name} منتشر نشده است.",
        )
        self.assertContains(response, reverse("content:article_list"))
