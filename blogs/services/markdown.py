from dataclasses import dataclass
from html import unescape
from html.parser import HTMLParser
from xml.etree import ElementTree

import nh3
from django.utils.safestring import SafeString, mark_safe
from markdown import Markdown
from markdown.extensions.toc import slugify_unicode
from markdown.treeprocessors import Treeprocessor
from pygments.token import STANDARD_TYPES

from .reading_time import estimate_reading_time


HEADINGS = {"h1", "h2", "h3", "h4", "h5", "h6"}
BLOCK_TAGS = HEADINGS | {"blockquote", "br", "div", "li", "p", "td", "th", "tr"}
HTML_CLEANER = nh3.Cleaner(
    tags=BLOCK_TAGS
    | {
        "a",
        "code",
        "del",
        "em",
        "hr",
        "img",
        "ol",
        "pre",
        "span",
        "strong",
        "table",
        "tbody",
        "thead",
        "ul",
    },
    clean_content_tags={"iframe", "script", "style", "svg", "template"},
    attributes={
        **{heading: {"id"} for heading in HEADINGS},
        "a": {"href", "title"},
        "div": {"aria-label", "role", "tabindex"},
        "img": {"alt", "src", "title"},
        "ol": {"start"},
        "td": {"align"},
        "th": {"align"},
    },
    allowed_classes={
        "div": {"article-code", "article-table", "arithmatex"},
        "span": {"arithmatex", *STANDARD_TYPES.values()},
    },
    url_schemes={"http", "https", "mailto"},
)


@dataclass(frozen=True)
class Section:
    id: str
    title: str
    children: tuple["Section", ...]


@dataclass(frozen=True)
class RenderedArticle:
    html: SafeString
    plain_text: str
    sections: tuple[Section, ...]
    reading_minutes: int
    has_math: bool


class ScrollableTables(Treeprocessor):
    def run(self, root):
        for parent in list(root.iter()):
            for index, child in enumerate(list(parent)):
                if child.tag == "table":
                    wrapper = ElementTree.Element(
                        "div",
                        {
                            "class": "article-table",
                            "tabindex": "0",
                            "role": "region",
                            "aria-label": "表格",
                        },
                    )
                    parent.remove(child)
                    wrapper.append(child)
                    parent.insert(index, wrapper)


class ArticleText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.prose = []
        self.code = []
        self.formula_count = 0
        self.math_tag = None
        self.in_code = False

    def handle_starttag(self, tag, attrs):
        if "arithmatex" in dict(attrs).get("class", "").split():
            self.math_tag = tag
            self.formula_count += 1
            self.prose.append(" ")
        elif tag == "pre":
            self.in_code = True
        elif tag in BLOCK_TAGS:
            self.prose.append(" ")

    def handle_endtag(self, tag):
        if tag == self.math_tag:
            self.math_tag = None
        elif tag == "pre":
            self.in_code = False
            self.code.append(" ")
        elif tag in BLOCK_TAGS:
            self.prose.append(" ")

    def handle_data(self, data):
        if self.math_tag is None:
            (self.code if self.in_code else self.prose).append(data)


def heading_id(title, separator):
    return "section-" + (slugify_unicode(title, separator) or "heading")


def toc_sections(tokens):
    return tuple(
        Section(
            token["id"],
            unescape(token["name"]) or "公式",
            toc_sections(token["children"]),
        )
        for token in tokens
    )


def render_markdown(source):
    """Return sanitized article HTML and metadata for reading or editor preview."""
    markdown = Markdown(
        extensions=[
            "tables",
            "toc",
            "sane_lists",
            "pymdownx.tilde",
            "pymdownx.highlight",
            "pymdownx.superfences",
            "pymdownx.arithmatex",
        ],
        extension_configs={
            "tables": {"use_align_attribute": True},
            "toc": {"toc_depth": "2-3", "slugify": heading_id, "marker": ""},
            "pymdownx.tilde": {"subscript": False},
            "pymdownx.highlight": {
                "css_class": "article-code",
                "guess_lang": False,
                "stripnl": False,
            },
            "pymdownx.arithmatex": {"generic": True},
        },
    )
    # Inline and block HTML are shown as source text. Sanitize the generated HTML too.
    markdown.preprocessors.deregister("html_block")
    markdown.inlinePatterns.deregister("html")
    markdown.treeprocessors.register(ScrollableTables(markdown), "scrollable_tables", 5)

    cleaned = HTML_CLEANER.clean(markdown.convert(source))
    sections = toc_sections(markdown.toc_tokens)
    if sum(1 + len(section.children) for section in sections) < 2:
        sections = ()

    text = ArticleText()
    text.feed(cleaned)
    text.close()
    return RenderedArticle(
        html=mark_safe(cleaned),
        plain_text=" ".join("".join(text.prose).split())
        or " ".join("".join(text.code).split()),
        sections=sections,
        reading_minutes=estimate_reading_time(
            "".join(text.prose), "".join(text.code), text.formula_count
        ),
        has_math=text.formula_count > 0,
    )
