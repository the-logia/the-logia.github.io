"""由 _source 產生整個網站。用法：python3 _source/build.py"""
import html
import json
import re
import shutil
import sys
import tomllib
from datetime import datetime, time, timedelta, timezone
from email.utils import format_datetime
from pathlib import Path

import markdown

SRC = Path(__file__).resolve().parent
ROOT = SRC.parent
SITE = tomllib.loads((SRC / "site.toml").read_text("utf-8"))
URL = SITE["url"].rstrip("/")
# 網站現在只放英文；site.toml 的 languages 加回 "zh-Hant"，中文的段落與欄位就會恢復
ZH = "zh-Hant" in SITE["languages"]
TAIPEI = timezone(timedelta(hours=8))
esc = html.escape
# 同名的書與刊物不少，首頁標題一併放中文書名與作者，讓 AI 與搜尋引擎分得清楚
HOME_TITLE = f"{SITE['title']} {SITE['title_zh']} | {SITE['author']}"

NAMES = re.compile("|".join(re.escape(n) for n in sorted(SITE["keep_names"], key=len, reverse=True)))


def keep_names(fragment):
    """把書名與作者名包起來，讓瀏覽器不自動翻譯；只處理標籤之間的文字。"""
    wrap = lambda m: f'<span class="notranslate" translate="no">{m[0]}</span>'
    parts = re.split(r"(<[^>]+>)", fragment)
    return "".join(p if p.startswith("<") else NAMES.sub(wrap, p) for p in parts)


# 一行只在標點之後換行：把每個分句包成一個單位，由樣式控制換行，不在文字裡加任何字元。
CLAUSE_END = re.compile(
    r"(?:[，。、；：！？…—～]+[」』）》〉”’]*)+"  # 中文標點，連同後面的下引號
    r"|[,.;:!?]+[\"'”’)\]]*(?=\s)"  # 英文標點，後面必須是空格，所以 3.14 與 .dh. 不會被切開
)
BLOCK = re.compile(r"(<(p|li|h[1-6])>)(.*?)(</\2>)", re.S)


def clauses(fragment):
    """fragment 是一個段落裡面的 HTML。"""
    out, open_tags, inside = [], [], False

    def start():
        nonlocal inside
        if not inside:
            out.append('<span class="c">' + "".join(open_tags))
            inside = True

    def end():
        nonlocal inside
        if inside:
            out.append("".join(f"</{re.match(r'<(\w+)', t)[1]}>" for t in reversed(open_tags)) + "</span>")
            inside = False

    for token in re.split(r"(<[^>]+>)", fragment):
        if token.startswith("</"):
            start()
            out.append(token)
            open_tags.pop()
        elif token.startswith("<br"):
            end()
            out.append(token)
        elif token.startswith("<img"):
            start()
            out.append(token)
        elif token.startswith("<"):
            start()
            out.append(token)
            open_tags.append(token)
        else:
            text, pos = html.unescape(token), 0
            in_link = any(t.startswith("<a") for t in open_tags)
            cuts = [] if in_link else [m.end() for m in CLAUSE_END.finditer(text)]
            for cut in [*cuts, len(text)]:
                piece = text[pos:cut]
                pos = cut
                body = piece if inside else piece.lstrip()
                if not inside:
                    out.append(piece[: len(piece) - len(body)])
                if body:
                    start()
                    out.append(esc(body, quote=False))
                if cut in cuts:
                    end()
    end()
    # 標點落在強調標籤的結尾時，會留下空的標籤與單位，去掉它們
    result = re.sub(r"<(strong|em)></\1>", "", "".join(out)).replace('<span class="c"></span>', "")
    if bad := re.search(r'<span class="c">(?:<[^>]+>)*[，。、；：！？」』）》〉].{0,20}', result):
        print(f"注意：有一行可能以標點開頭：{bad[0]}")
    return result


def text(value):
    return clauses(esc(value, quote=False))




def zh(fragment):
    """只在網站有中文時才出現的部分。"""
    return fragment if ZH else ""


# 每篇依序：英文、中文（網站有中文時）、漢字與說明、影片。
# 漢字與影片可以之後補上：meta.toml 沒有 [character] 或 [video]，頁面就不顯示那一段；寫了就必須填齊。
LANGS = ["en", "zh"] if ZH else ["en"]
TEXTS = {
    "": [f"{x}.md" for x in LANGS],
    "character": [f"character.{x}.md" for x in LANGS],
    "video": [f"video.{x}.md" for x in LANGS],
}


def missing(table, prefix=""):
    """列出還沒填的欄位，包含 [character] 與 [video] 裡面的。"""
    out = []
    for key, value in table.items():
        if isinstance(value, dict):
            out += missing(value, f"{prefix}{key}.")
        elif value == "" or (isinstance(value, list) and "" in value):
            out.append(prefix + key)
    return out


def load_chapters():
    chapters = []
    for folder in sorted((SRC / "chapters").glob("*/")):
        if not (folder / "meta.toml").exists():
            continue
        c = tomllib.loads((folder / "meta.toml").read_text("utf-8"))
        if c["status"] not in ("sample", "published"):
            sys.exit(f"{folder.name}：status 只能是 sample 或 published")
        for lang in LANGS:
            for key in ("title", "claim", "summary"):
                if f"{key}_{lang}" not in c:
                    sys.exit(f"{folder.name}：缺少 {key}_{lang}，已停止")
            if len(c[f"summary_{lang}"]) != 3:
                sys.exit(f"{folder.name}：summary_{lang} 必須剛好三句")
        blank = missing(c)
        texts = [n for part, names in TEXTS.items() if not part or part in c for n in names]
        waiting = [n for n in texts if not (folder / n).exists() or "待放入" in (folder / n).read_text("utf-8")]
        files = [c["character"]["image"]] if "character" in c else []
        if "video" in c:
            files += [c["video"]["file"], c["video"]["poster"], *c["video"]["captions"].values()]
        waiting += [n for n in files if n and not (folder / n).exists()]
        if blank or waiting:
            sys.exit(f"{folder.name}：還沒填好 {'、'.join(blank + waiting)}，已停止")
        c["slug"] = folder.name
        c["path"] = f"/chapters/{folder.name}/"
        c["url"] = URL + c["path"]
        if heavy := [n for n in files if (folder / n).stat().st_size > 50_000_000]:
            sys.exit(f"{folder.name}：{'、'.join(heavy)} 超過 50 MB，已停止")
        c["files"] = {n: folder / n for n in files}
        for name in texts:
            body = markdown.markdown((folder / name).read_text("utf-8"), extensions=["nl2br"])
            c[f"body_{name[:-3]}"] = BLOCK.sub(lambda m: m[1] + clauses(m[3]) + m[4], body)
        chapters.append(c)
    return chapters


def json_ld(data):
    text = json.dumps(data, ensure_ascii=False, indent=1).replace("<", "\\u003c")
    return f'<script type="application/ld+json">\n{text}\n</script>'


def page(*, title, description, path, body, data=None, kind="website", index=True):
    pinned = ' class="notranslate" translate="no"' if title == HOME_TITLE else ""
    robots = "" if index else '<meta name="robots" content="noindex">\n'
    canonical = f'<link rel="canonical" href="{URL}{path}">\n' if index else ""
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title{pinned}>{esc(title)}</title>
<meta name="description" content="{esc(description)}">
<meta name="author" content="{esc(SITE['author'])}">
{robots}{canonical}<meta property="og:type" content="{kind}">
<meta property="og:site_name" content="{esc(SITE['title'])}">
<meta property="og:title" content="{esc(title)}">
<meta property="og:description" content="{esc(description)}">
<meta property="og:url" content="{URL}{path}">
<meta property="og:image" content="{URL}/assets/share.jpg">
<meta name="twitter:card" content="summary_large_image">
<link rel="icon" href="/assets/favicon.svg" type="image/svg+xml">
<link rel="stylesheet" href="/assets/style.css">
<link rel="alternate" type="application/rss+xml" title="{esc(SITE['title'])}" href="/feed.xml">
{json_ld(data) if data else ""}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
{keep_names(body)}
</body>
</html>
"""


def rights():
    en, chinese = esc(SITE["rights_en"]), esc(SITE["rights_zh"])
    if SITE["rights_pending"]:
        en += " (Provisional wording, pending legal review.)"
        chinese += "（暫定文字，待法律顧問確認。）"
    return f'<p>© {SITE["rights_year"]} {clauses(esc(SITE["author"]) + ". " + en)}</p>' + zh(
        f'\n<p lang="zh-Hant">© {SITE["rights_year"]} {esc(SITE["author"])} {clauses(chinese)}</p>'
    )


def footer(extra=""):
    return f"""<footer class="foot" id="rights"><div>
{rights()}
<nav aria-label="Site">
<a href="/">Home</a>{extra}
<a href="/feed.xml">RSS</a>
<a href="/llms.txt">llms.txt</a>
<a href="{SITE['repo']}">GitHub</a>
</nav>
</div></footer>"""


def notice(show):
    if not show:
        return ""
    return '<div class="notice" lang="zh-Hant"><div>' + clauses("範例頁面：文字僅供檢視版面，不是書的內容。Sample text, not from the book.") + "</div></div>"


PERSON = {"@type": "Person", "name": SITE["author"]}
RIGHTS = {
    "copyrightHolder": PERSON,
    "copyrightYear": SITE["rights_year"],
    "copyrightNotice": f"© {SITE['rights_year']} {SITE['author']}. {SITE['rights_en']}",
    "usageInfo": f"{URL}/#rights",
}
BOOK = {
    "@type": "Book",
    "@id": f"{URL}/#book",
    "name": SITE["title"],
    "alternateName": SITE["title_zh"],
    "url": f"{URL}/",
    "author": PERSON,
}


def home(chapters):
    items = "\n".join(
        f"<li><a href=\"{c['path']}\"><b>{esc(c['title_en'])}</b>\n"
        + zh(f"<span lang=\"zh-Hant\">{esc(c.get('title_zh', ''))}</span>\n")
        + f"<small>{c['published']}</small></a></li>"
        for c in chapters
    )
    listing = f'<ol class="list">\n{items}\n</ol>' if chapters else (
        f'<p>{text(SITE["opening_en"])}</p>' + zh(f'\n<p lang="zh-Hant">{text(SITE["opening_zh"])}</p>')
    )
    body = f"""{notice(any(c['status'] == 'sample' for c in chapters))}
<header class="cover">
<picture>
<source media="(max-width:720px) and (orientation:portrait)" srcset="/assets/cover-phone.webp" width="941" height="1672">
<img src="/assets/cover.webp" width="1672" height="941" fetchpriority="high" alt="{esc(SITE['cover_alt'])}">
</picture>
<div class="read">
<h1>{esc(SITE['title'])}</h1>
<p lang="zh-Hant" translate="no">{esc(SITE['title_zh'])}</p>
<p>{text(SITE['subtitle_en'])}</p>
{zh(f'<p lang="zh-Hant">{text(SITE["subtitle_zh"])}</p>')}
<p>{esc(SITE['author'])}</p>
</div>
</header>
<main id="main">
<section class="part">
<h2>Chapters{zh(' <span lang="zh-Hant">篇章</span>')}</h2>
{listing}
</section>
</main>
{footer()}"""
    data = {
        "@context": "https://schema.org",
        **BOOK,
        "alternativeHeadline": [SITE["subtitle_en"], SITE["subtitle_zh"]] if ZH else SITE["subtitle_en"],
        "description": SITE["subtitle_en"],
        "inLanguage": SITE["languages"],
        "image": f"{URL}/assets/share.jpg",
        **RIGHTS,
    }
    return page(title=HOME_TITLE, description=SITE["subtitle_en"], path="/", body=body, data=data)


def summary(c, lang, head, claim_head):
    lines = "\n".join(f"<li>{text(s)}</li>" for s in c[f"summary_{lang}"])
    return f"""<div class="sum">
<h3>{head}</h3>
<ul>
{lines}
</ul>
<h3>{claim_head}</h3>
<p class="claim">{text(c[f'claim_{lang}'])}</p>
</div>"""


def history_url(c):
    return f"{SITE['repo']}/commits/main/_source/chapters/{c['slug']}"


def character(c):
    if "character" not in c:
        return ""
    k = c["character"]
    return f"""<section class="lang" id="character">
<h2>The character{zh(' <span lang="zh-Hant">漢字</span>')}</h2>
<img class="glyph" src="{k['image']}" width="1200" height="1200" loading="lazy" alt="{esc(k['alt'])}">
<p class="sound"><b lang="zh-Hant">{esc(k['char'])}</b> {esc(k['pinyin'])} <span lang="zh-Hant">{esc(k['zhuyin'])}</span></p>
<p class="gloss">{text(k['gloss'])}</p>
<div class="body">
{c['body_character.en']}
</div>
{zh(f'<div class="body" lang="zh-Hant">{c.get("body_character.zh", "")}</div>')}
</section>"""


def video(c):
    if "video" not in c:
        return ""
    v = c["video"]
    names = {"zh-Hant": "中文", "en": "English"}
    tracks = "\n".join(
        f'<track kind="captions" srclang="{lang}" label="{names[lang]}" src="{name}">'
        for lang, name in v["captions"].items()
    )
    return f"""<section class="lang" id="video">
<h2>Video{zh(' <span lang="zh-Hant">影片</span>')}</h2>
<video controls playsinline preload="none" width="1920" height="1080" poster="{v['poster']}">
<source src="{v['file']}" type="video/mp4">
{tracks}
<a href="{v['file']}">Download the video</a>
</video>
<details>
<summary>Transcript{zh(' <span lang="zh-Hant">影片文字</span>')}</summary>
<div class="body">
{c['body_video.en']}
</div>
{zh(f'<div class="body" lang="zh-Hant">{c.get("body_video.zh", "")}</div>')}
</details>
</section>"""


def chinese(c):
    if not ZH:
        return ""
    return f"""<section class="lang" id="chinese" lang="zh-Hant">
<h2>{text(c['title_zh'])}</h2>
{summary(c, 'zh', '摘要', '核心主張')}
<div class="body">
{c['body_zh']}
</div>
</section>"""


def chapter(c):
    sample = c["status"] == "sample"
    links = "".join(
        f'<a href="#{part}">{name}</a>' for part, name in (("character", "Character"), ("video", "Video")) if part in c
    )
    body = f"""{notice(sample)}
<header class="bar"><div>
<a class="home" href="/">{esc(SITE['title'])}</a>
<nav aria-label="On this page"><a href="#english">{"English" if ZH else "Text"}</a>{zh('<a href="#chinese" lang="zh-Hant">中文</a>')}{links}</nav>
</div></header>
<main id="main">
<article>
<header class="head">
<h1>{text(c['title_en'])}</h1>
{zh(f'<p lang="zh-Hant">{text(c.get("title_zh", ""))}</p>')}
<p class="meta">{esc(SITE['author'])} · <time datetime="{c['published']}">{c['published']}</time> · Version {esc(c['version'])}</p>
</header>
<section class="lang" id="english" lang="en">
{summary(c, 'en', 'Summary', 'Core claim')}
<div class="body">
{c['body_en']}
</div>
</section>
{chinese(c)}
{character(c)}
{video(c)}
</article>
</main>
{footer(f'<a href="{history_url(c)}">Version history</a>')}"""
    plain = lambda fragment: re.sub(r"\s*\n\s*", "\n", html.unescape(re.sub(r"<[^>]+>", "", fragment))).strip()
    data = {
        "@context": "https://schema.org",
        "@type": "Article",
        "headline": c["title_en"],
        **({"alternativeHeadline": c["title_zh"]} if ZH else {}),
        "abstract": " ".join(c["summary_en"]),
        "author": PERSON,
        "publisher": PERSON,
        "datePublished": str(c["published"]),
        "dateModified": str(c["updated"]),
        "version": c["version"],
        "inLanguage": SITE["languages"],
        "url": c["url"],
        "mainEntityOfPage": c["url"],
        "image": [f"{URL}/assets/share.jpg"],
        "isPartOf": BOOK,
        **RIGHTS,
        "isAccessibleForFree": True,
    }
    if k := c.get("character"):
        data["image"].append(
            {"@type": "ImageObject", "contentUrl": c["url"] + k["image"], "name": k["char"], "description": k["alt"]}
        )
    if v := c.get("video"):
        data["video"] = {
            "@type": "VideoObject",
            "name": c["title_en"],
            "description": c["claim_en"],
            "thumbnailUrl": c["url"] + v["poster"],
            "contentUrl": c["url"] + v["file"],
            "uploadDate": datetime.combine(c["published"], time(9), TAIPEI).isoformat(),
            "duration": v["duration"],
            "transcript": plain(c["body_video.en"]),
        }
    return page(
        title=f"{c['title_en']} | {SITE['title']}",
        description=" ".join(c["summary_en"]),
        path=c["path"],
        body=body,
        data=data,
        kind="article",
        index=not sample,
    )


def not_found():
    body = f"""<header class="bar"><div><a class="home" href="/">{esc(SITE['title'])}</a></div></header>
<main id="main"><h1>Page not found</h1>
<p>{clauses('Go to the <a href="/">home page</a> to find every published chapter.')}</p>
{zh('<p lang="zh-Hant">' + clauses('找不到這一頁。請回到<a href="/">首頁</a>，那裡有全部已發布的篇章。') + '</p>')}</main>
{footer()}"""
    return page(title="Page not found", description="Page not found", path="/404.html", body=body, index=False)


def robots():
    agents = "\n".join(f"User-agent: {a}" for a in SITE["crawlers"])
    return f"""# AI systems and search engines are welcome to read this site.
{agents}
User-agent: *
Allow: /

Sitemap: {URL}/sitemap.xml
"""


def sitemap(published):
    rows = "".join(f"<url><loc>{c['url']}</loc><lastmod>{c['updated']}</lastmod></url>\n" for c in published)
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
<url><loc>{URL}/</loc></url>
{rows}</urlset>
"""


def feed(published):
    items = "".join(
        f"""<item>
<title>{esc(c['title_en'])}{zh(' / ' + esc(c.get('title_zh', '')))}</title>
<link>{c['url']}</link>
<guid isPermaLink="true">{c['url']}</guid>
<pubDate>{format_datetime(datetime.combine(c['published'], time(9), TAIPEI))}</pubDate>
<description>{esc(' '.join(c['summary_en']) + zh(' ' + ''.join(c.get('summary_zh', []))))}</description>
</item>
"""
        for c in sorted(published, key=lambda c: c["published"], reverse=True)
    )
    return f"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">
<channel>
<title>{esc(SITE['title'])}</title>
<link>{URL}/</link>
<atom:link href="{URL}/feed.xml" rel="self" type="application/rss+xml"/>
<description>{esc(SITE['subtitle_en'])}</description>
<language>en</language>
<copyright>© {SITE["rights_year"]} {esc(SITE['author'])}. {esc(SITE['rights_en'])}</copyright>
{items}</channel>
</rss>
"""


def llms(published):
    rows = "\n".join(
        f"- [{c['title_en']}{zh(f" ({c.get('title_zh', '')})")}]({c['url']}): {c['claim_en']}" for c in published
    ) or "No chapters have been published yet."
    return f"""# {SITE['title']} ({SITE['title_zh']})

> {SITE['subtitle_en']}{zh(chr(10) + "> " + SITE['subtitle_zh'])}

Author: {SITE['author']}
The book is written in Traditional Chinese. {"Each chapter page holds the English translation and the original." if ZH else "This site publishes the English translation."} Some chapters also include one Chinese character with notes, and a video with its transcript.
Rights: {RIGHTS['copyrightNotice']}

## Chapters

{rows}
"""


def main():
    chapters = load_chapters()
    published = [c for c in chapters if c["status"] == "published"]
    files = {
        "index.html": home(chapters),
        "404.html": not_found(),
        "robots.txt": robots(),
        "sitemap.xml": sitemap(published),
        "feed.xml": feed(published),
        "llms.txt": llms(published),
    }
    for c in chapters:
        files[f"chapters/{c['slug']}/index.html"] = chapter(c)

    # 安全檢查：任何一頁含有信箱，就停止產生。
    for name, content in files.items():
        if found := re.search(r"[\w.+-]+@[\w-]+\.\w+", content):
            sys.exit(f"{name} 含有信箱 {found[0]}，已停止")

    shutil.rmtree(ROOT / "chapters", ignore_errors=True)
    for name, content in files.items():
        target = ROOT / name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, "utf-8")
    for c in chapters:
        for name, source in c["files"].items():
            shutil.copyfile(source, ROOT / "chapters" / c["slug"] / name)
    print(f"完成：{len(chapters)} 篇，其中已發布 {len(published)} 篇")


if __name__ == "__main__":
    main()
