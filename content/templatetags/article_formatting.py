import re
from html import unescape
from urllib.parse import urlsplit

from django import template
from django.utils.html import escape, strip_tags
from django.utils.safestring import mark_safe

register = template.Library()

_FENCE_START_RE = re.compile(r"^\s{0,3}```")
_FENCE_END_RE = re.compile(r"^\s{0,3}`{2,}\s*$")
_HEADING_RE = re.compile(r"^\s{0,3}(#{1,6})\s+(.+?)\s*#*\s*$")
_UNORDERED_LIST_RE = re.compile(r"^\s{0,3}[-+*]\s+(.+)$")
_ORDERED_LIST_RE = re.compile(r"^\s{0,3}(?:\d+|[۰-۹]+|[٠-٩]+)[.)]\s+(.+)$")
_BLOCKQUOTE_RE = re.compile(r"^\s{0,3}>\s?(.*)$")
_INLINE_RE = re.compile(
    r"`(?P<code>[^`\n]+)`"
    r"|\[(?P<label>[^\]]+)\]\((?P<url>[^)\s]+)\)"
    r"|(?P<strong>\*\*.+?\*\*|__.+?__)"
    r"|(?P<em>(?<!\*)\*(?!\s)[^*\n]+?\*(?!\*)|(?<!_)_(?!\s)[^_\n]+?_(?!_))"
)


def _safe_link_target(target):
    if "\\" in target or target != target.strip():
        return None
    if any(ord(character) < 0x20 or ord(character) == 0x7F for character in target):
        return None

    try:
        parsed = urlsplit(target)
    except ValueError:
        return None

    scheme = parsed.scheme.lower()
    if scheme in {"http", "https"}:
        return target if parsed.netloc else None
    if scheme == "mailto":
        return target if parsed.path else None
    if scheme or parsed.netloc or target.startswith("//"):
        return None
    return target


def _render_inline(text):
    rendered = []
    cursor = 0

    for match in _INLINE_RE.finditer(text):
        rendered.append(str(escape(text[cursor:match.start()])))

        if match.group("code") is not None:
            token = f"<code>{escape(match.group('code'))}</code>"
        elif match.group("label") is not None:
            label = _render_inline(match.group("label"))
            target = _safe_link_target(match.group("url"))
            if target is None:
                token = label
            else:
                token = f'<a href="{escape(target)}">{label}</a>'
        elif match.group("strong") is not None:
            token = f"<strong>{escape(match.group('strong')[2:-2])}</strong>"
        else:
            token = f"<em>{escape(match.group('em')[1:-1])}</em>"

        rendered.append(str(token))
        cursor = match.end()

    rendered.append(str(escape(text[cursor:])))
    return "".join(rendered)


def _render_article_body(value, title=""):
    lines = str(value or "").splitlines()
    blocks = []
    paragraph = []
    list_type = None
    list_items = []
    code_lines = None
    first_content = True

    def flush_paragraph():
        if paragraph:
            blocks.append(f'<p dir="auto">{_render_inline(" ".join(paragraph))}</p>')
            paragraph.clear()

    def flush_list():
        nonlocal list_type
        if list_items:
            items = "".join(f"<li>{_render_inline(item)}</li>" for item in list_items)
            blocks.append(f"<{list_type}>{items}</{list_type}>")
            list_items.clear()
        list_type = None

    index = 0
    while index < len(lines):
        line = lines[index]
        stripped = line.strip()

        if code_lines is not None:
            if _FENCE_END_RE.match(line):
                blocks.append(f"<pre><code>{escape(chr(10).join(code_lines))}</code></pre>")
                code_lines = None
            else:
                code_lines.append(line)
            first_content = False
            index += 1
            continue

        if _FENCE_START_RE.match(line):
            flush_paragraph()
            flush_list()
            code_lines = []
            first_content = False
            index += 1
            continue

        if not stripped:
            flush_paragraph()
            flush_list()
            index += 1
            continue

        heading = _HEADING_RE.match(line)
        if heading:
            flush_paragraph()
            flush_list()
            heading_text = heading.group(2).strip()
            if not (first_content and title and heading_text == title.strip()):
                level = min(max(len(heading.group(1)), 2), 4)
                blocks.append(f"<h{level}>{_render_inline(heading_text)}</h{level}>")
            first_content = False
            index += 1
            continue

        quote = _BLOCKQUOTE_RE.match(line)
        if quote:
            flush_paragraph()
            flush_list()
            quote_lines = []
            while index < len(lines):
                quote_line = _BLOCKQUOTE_RE.match(lines[index])
                if not quote_line:
                    break
                quote_lines.append(quote_line.group(1).strip())
                index += 1
            blocks.append(f'<blockquote><p dir="auto">{_render_inline(" ".join(quote_lines))}</p></blockquote>')
            first_content = False
            continue

        unordered_item = _UNORDERED_LIST_RE.match(line)
        ordered_item = _ORDERED_LIST_RE.match(line)
        if unordered_item or ordered_item:
            flush_paragraph()
            current_list_type = "ul" if unordered_item else "ol"
            if list_type != current_list_type:
                flush_list()
                list_type = current_list_type
            list_items.append((unordered_item or ordered_item).group(1).strip())
            first_content = False
            index += 1
            continue

        flush_list()
        if stripped in {"---", "***", "___"}:
            flush_paragraph()
            blocks.append("<hr>")
        else:
            paragraph.append(stripped)
        first_content = False
        index += 1

    if code_lines is not None:
        blocks.append(f"<pre><code>{escape(chr(10).join(code_lines))}</code></pre>")
    flush_paragraph()
    flush_list()
    return mark_safe("\n".join(blocks))


@register.filter
def render_article_body(value, title=""):
    """Render the safe Markdown subset used by article content."""
    return _render_article_body(value, title)


@register.filter
def article_excerpt(value, title=""):
    plain_text = unescape(strip_tags(_render_article_body(value, title)))
    return " ".join(plain_text.split())
