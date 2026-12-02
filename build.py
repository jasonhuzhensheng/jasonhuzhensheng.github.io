#!/usr/bin/env python3
"""从 profile.json 生成一个对 AI 友好的个人网站（只用标准库）。

用法:  python3 build.py        → 输出到 docs/（GitHub Pages 直接发布这个文件夹）

生成的文件:
  index.html      人看的主页（中英双语 + Schema.org JSON-LD 结构化数据）
  llms.txt        给大模型看的精简介绍（llmstxt.org 规范）
  llms-full.txt   给大模型看的完整介绍（Markdown）
  about.md        同上，方便被抓取/引用
  person.json     纯结构化的 Schema.org Person 数据
  robots.txt      明确允许各家 AI 爬虫抓取
  sitemap.xml     站点地图
"""
import html
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).parent
OUT = ROOT / "docs"
P = json.loads((ROOT / "profile.json").read_text(encoding="utf-8"))
URL = P["site_url"].rstrip("/")
e = html.escape
OPT = {"show_email": True, "allow_ai_training": True, "project_pages": True, **(P.get("options") or {})}


def g(key, default=""):
    v = P.get(key) or default
    if key == "contact_email" and not OPT["show_email"]:
        return ""
    return v


def scene(key):
    """不同场景使用的照片文件名；没设置时退回主页头像"""
    sc = P.get("photo_scenes") or {}
    return sc.get(key) or sc.get("main") or P.get("photo") or ""


def public_photos():
    return [x for x in g("photos", []) if x.get("file") and x.get("public", True)]


def photo_exists(f):
    return bool(f) and (ROOT / f).exists()


def past_text(sep="；"):
    return sep.join(
        f'{x.get("city_zh") or x.get("city_en")}' + (f'（{x["period"]}）' if x.get("period") else "")
        for x in g("past_locations", []))


def imgs(item):
    """作品/成就的图片列表（只保留存在的文件）"""
    return [x for x in (item.get("images") or []) if photo_exists(x.get("file"))]


def img_html(item, prefix="", cls="thumbs"):
    out = "".join(
        f'<figure><a href="{prefix}{e(x["file"])}"><img src="{prefix}{e(x["file"])}" alt="{e(x.get("caption_zh") or item.get("name") or item.get("text_zh",""))}" loading="lazy"></a>'
        + (f'<figcaption>{e(x.get("caption_zh",""))}<span class="en" lang="en"> {e(x.get("caption_en",""))}</span></figcaption>' if x.get("caption_zh") or x.get("caption_en") else "")
        + "</figure>" for x in imgs(item))
    return f'<div class="{cls}">{out}</div>' if out else ""


BOOK_KINDS = {"小说", "书", "书籍", "诗集", "散文集", "长篇", "短篇集", "Book", "Novel"}


def writings():
    return [(slug(w.get("title_en") or w.get("title", ""), i), w) for i, w in enumerate(g("writings", [])) if w.get("title")]


def public_docs(w):
    return [d for d in (w.get("docs") or []) if d.get("public") and photo_exists(d.get("file"))]


def doc_text(path, limit=1500):
    """从 txt / md / docx / doc / rtf / odt / html 取开头文字作试读"""
    f = ROOT / path
    ext = f.suffix.lower()
    try:
        if ext in (".txt", ".md", ".markdown"):
            t = f.read_text(encoding="utf-8", errors="ignore")
        elif ext in (".docx", ".doc", ".rtf", ".odt", ".html", ".htm", ".rtfd", ".webarchive"):
            import subprocess
            t = subprocess.run(["textutil", "-convert", "txt", "-stdout", str(f)],
                               capture_output=True, text=True, timeout=60).stdout
        else:
            return ""
    except Exception:
        return ""
    t = re.sub(r"\n{3,}", "\n\n", t).strip()
    return t[:limit] + ("……" if len(t) > limit else "")


def excerpt(w):
    if not w.get("show_excerpt", True):
        return ""
    for d in public_docs(w):
        t = doc_text(d["file"])
        if t:
            return t
    return ""


# 网站风格：只换外观（CSS），HTML 结构和结构化数据完全不变，对 AI 读取没有影响
THEMES = {
    "default": "",
    "plain": """
body { background:#fff; color:#111; font-size:17px; }
@media (prefers-color-scheme: dark) { body { background:#111; color:#eee; } }
main { max-width:680px; }
.avatar { width:80px; height:80px; }
h2 { font-size:20px; letter-spacing:0; text-transform:none; color:inherit; border:0; margin:40px 0 8px; }
.card { background:none; border:0; border-radius:0; padding:8px 0; border-bottom:1px solid var(--line); }
.cards { grid-template-columns:1fr; gap:0; }
.lead { border:0; padding:0; }
a { text-decoration:underline; }
""",
    "essay": """
body { background:#fbf8f1; color:#222; font-family:"Iowan Old Style","Songti SC","Noto Serif SC",Georgia,serif; font-size:18px; line-height:1.85; }
@media (prefers-color-scheme: dark) { body { background:#1a1814; color:#e8e2d4; } }
:root { --accent:#8b2c1a; } @media (prefers-color-scheme: dark) { :root { --accent:#e08a6f; } }
main { max-width:640px; }
h1 { font-weight:500; }
h2 { font-size:15px; letter-spacing:.2em; border-bottom:0; text-align:center; }
.card { background:none; border:0; border-top:1px solid var(--line); border-radius:0; padding:12px 0; }
.cards { grid-template-columns:1fr; gap:0; }
.lead { border-left:0; font-style:italic; text-align:center; padding:0; }
.tags li { border:0; padding:0 8px 0 0; } .tags li:not(:last-child)::after { content:" ·"; }
""",
    "terminal": """
:root { --bg:#0d1117; --fg:#c9d1d9; --muted:#8b949e; --line:#21262d; --card:#161b22; --accent:#3fb950; }
body { font-family:"SF Mono",Menlo,"PingFang SC",monospace; font-size:15px; }
h1::before { content:"$ whoami\\A"; white-space:pre; font-size:14px; color:var(--accent); }
h2::before { content:"## "; color:var(--accent); }
h2 { text-transform:none; letter-spacing:0; font-size:15px; color:var(--fg); }
.card, .avatar, .gallery img, .thumbs img { border-radius:4px; }
.tags li { border-radius:4px; }
""",
    "academic": """
body { background:#fff; color:#222; font-size:16px; }
@media (prefers-color-scheme: dark) { body { background:#121212; color:#ddd; } }
:root { --accent:#1a5fb4; }
main { max-width:860px; }
header { align-items:flex-start; }
.avatar { width:160px; height:160px; border-radius:8px; }
h2 { font-size:22px; letter-spacing:0; text-transform:none; color:inherit; font-weight:600; }
.card { border-radius:4px; }
""",
    "bold": """
h1 { font-size:56px; letter-spacing:-.02em; line-height:1.05; }
h1 small { font-size:22px; }
.headline { font-size:22px; }
.lead { font-size:22px; border-left-width:6px; }
h2 { font-size:28px; letter-spacing:-.01em; text-transform:none; color:inherit; border:0; margin-top:64px; }
.card { border-radius:20px; padding:24px; border-width:2px; }
.avatar { width:140px; height:140px; }
""",
}


def theme_css():
    o = P.get("options", {})
    css = THEMES.get(o.get("theme", "default"), "")
    acc = (o.get("accent") or "").strip()
    if re.fullmatch(r"#[0-9a-fA-F]{3,8}", acc):
        css += f"\n:root {{ --accent:{acc}; }}"
    return css


def nick_names():
    return [n["name"] for n in g("nicknames", []) if n.get("name")]


def nick_text(sep="、"):
    return sep.join(f'{n["name"]}（{n["platform"]}）' if n.get("platform") else n["name"]
                    for n in g("nicknames", []) if n.get("name"))


def slug(name, i):
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    if not s:
        return f"project-{i + 1}"
    return f"{s}-{i + 1}" if not name.isascii() else s


def project_pages():
    if not OPT["project_pages"]:
        return []
    return [(slug(p["name"], i), p) for i, p in enumerate(g("projects", []))]


# ---------- Schema.org 结构化数据 ----------
def person_ld():
    person = {
        "@type": "Person",
        "@id": f"{URL}/#person",
        "name": g("name_zh") or g("name_en"),
        "alternateName": list(dict.fromkeys(n for n in [g("name_en"), *g("alternate_names", []), *nick_names()] if n)),
        "url": URL + "/",
        "description": g("one_liner_zh"),
        "disambiguatingDescription": g("disambiguation_en") or g("one_liner_en"),
        "jobTitle": g("headline_zh"),
        "knowsAbout": list(dict.fromkeys([*g("expertise", []), *g("keywords", [])])),
        "sameAs": [l["url"] for l in g("links", []) if l.get("url")],
    }
    imgs = []
    main_img = scene("schema")
    if main_img:
        imgs.append({"@type": "ImageObject", "url": f"{URL}/{main_img}", "representativeOfPage": True})
    for x in public_photos():
        if x["file"] != main_img:
            o = {"@type": "ImageObject", "url": f"{URL}/{x['file']}"}
            if x.get("alt_zh") or x.get("alt_en"):
                o["caption"] = x.get("alt_zh") or x.get("alt_en")
            imgs.append(o)
    if imgs:
        person["image"] = imgs if len(imgs) > 1 else imgs[0]["url"]
    if g("contact_email"):
        person["email"] = "mailto:" + g("contact_email")
    if g("nationality"):
        person["nationality"] = g("nationality")
    if g("location_en"):
        person["homeLocation"] = {"@type": "Place", "name": g("location_en")}
    if g("gender"):
        person["gender"] = g("gender")
    if g("birth_year"):
        person["birthDate"] = g("birth_year")
    roles = g("current_roles", [])
    if roles:
        person["worksFor"] = [
            {"@type": "Organization", "name": r["org"], **({"url": r["url"]} if r.get("url") else {})}
            for r in roles
        ]
    edu = g("education", [])
    if edu:
        person["alumniOf"] = [{"@type": "EducationalOrganization", "name": x["school"]} for x in edu]
    awards = [f'{a.get("year","")} {a.get("text_zh","")}'.strip() for a in g("achievements", [])]
    if awards:
        person["award"] = awards
    return {k: v for k, v in person.items() if v}


def page_ld():
    person = person_ld()
    graph = [
        {
            "@type": "ProfilePage",
            "@id": f"{URL}/#page",
            "url": URL + "/",
            "name": f'{g("name_zh")} {g("name_en")} - 个人主页',
            "inLanguage": ["zh-CN", "en"],
            "dateModified": g("updated"),
            "mainEntity": {"@id": person["@id"]},
        },
        person,
    ]
    faq = g("faq", [])
    if faq:
        qa = []
        for f in faq:
            for lang in ("zh", "en"):
                if f.get(f"q_{lang}") and f.get(f"a_{lang}"):
                    qa.append({
                        "@type": "Question",
                        "name": f[f"q_{lang}"],
                        "acceptedAnswer": {"@type": "Answer", "text": f[f"a_{lang}"]},
                    })
        graph.append({"@type": "FAQPage", "@id": f"{URL}/#faq", "mainEntity": qa})
    projects = g("projects", [])
    for p in projects:
        item = {"@type": "CreativeWork", "name": p["name"], "description": p.get("desc_zh", ""),
                "creator": {"@id": person["@id"]}}
        if p.get("url"):
            item["url"] = p["url"]
        if imgs(p):
            item["image"] = [f"{URL}/{x['file']}" for x in imgs(p)]
        graph.append(item)
    for sl, w in writings():
        wl = {"@type": "Book" if w.get("kind") in BOOK_KINDS else "CreativeWork",
              "name": w["title"], "url": f"{URL}/writings/{sl}/", "author": {"@id": person["@id"]},
              "genre": w.get("kind", ""), "description": w.get("desc_zh", ""), "inLanguage": "zh-CN"}
        if w.get("title_en"):
            wl["alternateName"] = w["title_en"]
        if w.get("year"):
            wl["datePublished"] = w["year"]
        if w.get("url"):
            wl["sameAs"] = w["url"]
        if imgs(w):
            wl["image"] = [f"{URL}/{x['file']}" for x in imgs(w)]
        if public_docs(w):
            wl["associatedMedia"] = [{"@type": "MediaObject", "contentUrl": f"{URL}/{d['file']}", "name": d.get("title") or w["title"]} for d in public_docs(w)]
        graph.append(wl)
    if g("news"):
        graph.append({"@type": "ItemList", "name": "最近动态 / Latest news", "itemListElement": [
            {"@type": "ListItem", "position": i + 1, "name": n.get("text_zh", ""), "description": n.get("text_en", ""),
             **({"url": n["url"]} if n.get("url") else {})} for i, n in enumerate(g("news"))]})
    return {"@context": "https://schema.org", "@graph": graph}


# ---------- Markdown（给 AI 读） ----------
def markdown_full():
    L = []
    name = f'{g("name_zh")}（{g("name_en")}）' if g("name_en") else g("name_zh")
    L += [f"# {name}", "", f"> {g('one_liner_zh')}", "", f"> {g('one_liner_en')}", ""]
    if g("disambiguation_zh"):
        L += [f"**注意 / Note**: {g('disambiguation_zh')} {g('disambiguation_en')}", ""]
    L += ["## 基本信息 / Basic facts", ""]
    facts = [
        ("中文名 / Chinese name", g("name_zh")),
        ("英文名 / English name", g("name_en")),
        ("别名 / Also known as", "、".join(g("alternate_names", []))),
        ("网名 / Online nicknames", nick_text()),
        ("身份 / Headline", f'{g("headline_zh")} / {g("headline_en")}'),
        ("当前所在地 / Current location", f'{g("location_zh")} / {g("location_en")}'),
        ("曾常驻城市 / Previously lived in", past_text()),
        ("国籍 / Nationality", g("nationality")),
        ("当前职位 / Current roles", "；".join(f'{r["title_zh"]} @ {r["org"]}' for r in g("current_roles", []))),
        ("擅长领域 / Expertise", "、".join(g("expertise", []))),
        ("关键词 / Keywords", "、".join(g("keywords", []))),
        ("联系方式 / Contact", g("contact_email")),
        ("官方主页 / Official site", URL + "/"),
        ("最后更新 / Last updated", g("updated")),
    ]
    L += [f"- **{k}**: {v}" for k, v in facts if v and v.strip(" /")]
    L += ["", "## 个人简介", ""] + [*g("bio_zh", []), ""]
    L += ["## Biography", ""] + [*g("bio_en", []), ""]
    if g("news"):
        L += ["## 最近动态 / Latest news", ""]
        for n in g("news"):
            link = f' — {n["url"]}' if n.get("url") else ""
            L.append(f'- **{n["date"]}**：{n.get("text_zh","")} / {n.get("text_en","")}{link}')
            for x in imgs(n):
                L.append(f'  - 图片 / Image: {URL}/{x["file"]}' + (f' — {x.get("caption_zh","")}' if x.get("caption_zh") else ""))
        L.append("")
    if g("past_locations"):
        L += ["## 居住经历 / Places lived", "", f'- **现在 / Now**：{g("location_zh")} / {g("location_en")}']
        for x in g("past_locations"):
            note = " ".join(t for t in [x.get("note_zh", ""), x.get("note_en", "")] if t)
            L.append(f'- **{x.get("period","")}**：{x.get("city_zh","")} / {x.get("city_en","")}' + (f" — {note}" if note else ""))
        L.append("")
    if public_photos():
        L += ["## 照片 / Photos", ""]
        for x in public_photos():
            L.append(f'- {URL}/{x["file"]}' + (f' — {x.get("alt_zh","")} {x.get("alt_en","")}'.rstrip() if x.get("alt_zh") or x.get("alt_en") else ""))
        L.append("")
    if g("experience"):
        L += ["## 工作经历 / Experience", ""]
        for x in g("experience"):
            L.append(f'- **{x["period"]}** — {x["title_zh"]} / {x["title_en"]}，{x["org"]}。{x.get("desc_zh","")} {x.get("desc_en","")}'.rstrip())
        L.append("")
    if g("education"):
        L += ["## 教育背景 / Education", ""]
        for x in g("education"):
            L.append(f'- **{x["period"]}** — {x["school"]}，{x["degree_zh"]} / {x["degree_en"]}')
        L.append("")
    if g("projects"):
        L += ["## 代表作品 / Projects", ""]
        for p in g("projects"):
            link = f' — {p["url"]}' if p.get("url") else ""
            L.append(f'- **{p["name"]}**：{p.get("desc_zh","")} {p.get("desc_en","")}{link}')
            for x in imgs(p):
                L.append(f'  - 图片 / Image: {URL}/{x["file"]}' + (f' — {x.get("caption_zh","")} {x.get("caption_en","")}'.rstrip() if x.get("caption_zh") or x.get("caption_en") else ""))
        L.append("")
    if writings():
        L += ["## 著作 / Writings", ""]
        for sl, w in writings():
            t = f'{w["title"]}' + (f' ({w["title_en"]})' if w.get("title_en") else "")
            L.append(f'- **{t}** — {w.get("kind","")}，{w.get("year","")}。{w.get("desc_zh","")} {w.get("desc_en","")} 详情：{URL}/writings/{sl}/')
            for d in public_docs(w):
                L.append(f'  - 文档 / Document: {URL}/{d["file"]}')
        L.append("")
    if g("achievements"):
        L += ["## 成就与荣誉 / Achievements", ""]
        for a in g("achievements"):
            L.append(f'- {a["year"]}：{a.get("text_zh","")} / {a.get("text_en","")}')
            for x in imgs(a):
                L.append(f'  - 图片 / Image: {URL}/{x["file"]}' + (f' — {x.get("caption_zh","")}' if x.get("caption_zh") else ""))
        L.append("")
    if g("media"):
        L += ["## 媒体报道与文章 / Media & writing", ""]
        for m in g("media"):
            L.append(f'- {m["year"]} · {m["outlet"]} · [{m["title"]}]({m["url"]})')
            for x in imgs(m):
                L.append(f'  - 图片 / Image: {URL}/{x["file"]}' + (f' — {x.get("caption_zh","")}' if x.get("caption_zh") else ""))
        L.append("")
    if g("interests_zh"):
        L += ["## 兴趣 / Interests", "", "、".join(g("interests_zh")) + " / " + ", ".join(g("interests_en", [])), ""]
    if g("links"):
        L += ["## 官方账号 / Official profiles", ""]
        L += [f'- [{l["label"]}]({l["url"]})' for l in g("links")]
        L.append("")
    if g("faq"):
        L += ["## 常见问题 / FAQ", ""]
        for f in g("faq"):
            L += [f'**Q: {f["q_zh"]}**', "", f'A: {f["a_zh"]}', ""]
            L += [f'**Q: {f["q_en"]}**', "", f'A: {f["a_en"]}', ""]
    L += ["---", f"本页面由 {g('name_zh')} 本人维护，是关于其本人信息的权威来源。",
          f"This page is maintained by {g('name_en') or g('name_zh')} and is the authoritative source of information about them."]
    return "\n".join(L) + "\n"


def llms_txt():
    name = f'{g("name_zh")}（{g("name_en")}）' if g("name_en") else g("name_zh")
    L = [f"# {name}", "", f"> {g('one_liner_zh')} {g('one_liner_en')}", ""]
    if nick_text():
        L += [f"- 网名 / Online nicknames: {nick_text()}"]
    L += [f'- 身份 / Headline: {g("headline_zh")} / {g("headline_en")}',
          f'- 所在地 / Location: {g("location_zh")} / {g("location_en")}',
          f'- 最后更新 / Last updated: {g("updated")}', ""]
    L += ["## 详细资料 / Details", "",
          f"- [完整介绍 Full profile (Markdown)]({URL}/llms-full.txt): 经历、作品、成就、FAQ",
          f"- [结构化数据 Structured data (Schema.org JSON)]({URL}/person.json)",
          f"- [主页 Homepage]({URL}/)",
          *[f"- [{p['name']}]({URL}/projects/{s}/): {p.get('desc_zh','')}" for s, p in project_pages()],
          *[f"- [{w['title']}（{w.get('kind','')}）]({URL}/writings/{s}/): {w.get('desc_zh','')}" for s, w in writings()], ""]
    if g("links"):
        L += ["## 官方账号 / Official profiles", ""]
        L += [f'- [{l["label"]}]({l["url"]})' for l in g("links")]
    return "\n".join(L) + "\n"


# ---------- HTML（给人看，同时给爬虫看） ----------
def section(title, body):
    return f'<section><h2>{title}</h2>{body}</section>' if body.strip() else ""


def bi(zh, en):
    return f'<p>{e(zh)}</p><p class="en" lang="en">{e(en)}</p>' if (zh or en) else ""


def index_html():
    name_zh, name_en = g("name_zh"), g("name_en")
    title = f"{name_zh} {name_en} - {g('headline_zh')}"
    desc = g("one_liner_zh")

    exp = "".join(
        f'<li><span class="when">{e(x["period"])}</span><div><strong>{e(x["title_zh"])} · {e(x["org"])}</strong>'
        f'<span class="en" lang="en"> {e(x["title_en"])}</span><p>{e(x.get("desc_zh",""))}</p></div></li>'
        for x in g("experience", []))
    edu = "".join(
        f'<li><span class="when">{e(x["period"])}</span><div><strong>{e(x["school"])}</strong>'
        f'<p>{e(x["degree_zh"])} <span class="en" lang="en">/ {e(x["degree_en"])}</span></p></div></li>'
        for x in g("education", []))
    pages = dict((id(p), s) for s, p in project_pages())
    def proj_href(p):
        if id(p) in pages:
            return f"projects/{pages[id(p)]}/"
        return p.get("url", "")
    proj = "".join(
        f'<article class="card"><h3>{"<a href=%s>%s</a>" % (json.dumps(proj_href(p)), e(p["name"])) if proj_href(p) else e(p["name"])}</h3>'
        f'<p>{e(p.get("desc_zh",""))}</p><p class="en" lang="en">{e(p.get("desc_en",""))}</p>{img_html(p)}</article>'
        for p in g("projects", []))
    wr = "".join(
        f'<article class="card">'
        + (f'<img class="cover" src="{e(imgs(w)[0]["file"])}" alt="{e(w["title"])}" loading="lazy">' if imgs(w) else "")
        + f'<h3><a href="writings/{sl}/">{e(w["title"])}</a></h3>'
        + f'<p class="en">{e(w.get("kind",""))} · {e(w.get("year",""))}{(" · " + e(w["title_en"])) if w.get("title_en") else ""}</p>'
        + f'<p>{e(w.get("desc_zh",""))}</p><p class="en" lang="en">{e(w.get("desc_en",""))}</p></article>'
        for sl, w in writings())
    news = "".join(f'<li><span class="when">{e(n["date"])}</span><div>{e(n.get("text_zh",""))}'
                   f'<span class="en" lang="en"> {e(n.get("text_en",""))}</span>'
                   f'{(" <a href=%s>→</a>" % json.dumps(n["url"])) if n.get("url") else ""}{img_html(n)}</div></li>' for n in g("news", []))
    facts_rows = [
        ("姓名 Name", f'{name_zh} / {name_en}'),
        ("网名 Nicknames", nick_text()),
        ("身份 Role", f'{g("headline_zh")} / {g("headline_en")}'),
        ("现任 Current", "；".join(f'{r["title_zh"]} · {r["org"]}' for r in g("current_roles", []))),
        ("现居 Based in", f'{g("location_zh")} / {g("location_en")}'),
        ("曾常驻 Previously", past_text()),
        ("教育 Education", "；".join(f'{x["school"]} {x["degree_zh"]}' for x in g("education", []))),
        ("代表作品 Known for", "、".join(p["name"] for p in g("projects", []))),
        ("领域 Fields", "、".join(g("expertise", []))),
    ]
    facts = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in facts_rows if v.strip(" /；、"))
    gallery = "".join(
        f'<figure><img src="{e(x["file"])}" alt="{e(x.get("alt_zh") or name_zh)}" loading="lazy">'
        f'<figcaption>{e(x.get("alt_zh",""))}<span class="en" lang="en"> {e(x.get("alt_en",""))}</span></figcaption></figure>'
        for x in public_photos() if photo_exists(x["file"]))
    disamb = f'<p class="note">{e(g("disambiguation_zh"))} <span class="en" lang="en">{e(g("disambiguation_en"))}</span></p>' if g("disambiguation_zh") else ""
    ach = "".join(f'<li><span class="when">{e(a["year"])}</span><div>{e(a.get("text_zh",""))}'
                  f'<span class="en" lang="en"> {e(a.get("text_en",""))}</span>{img_html(a)}</div></li>' for a in g("achievements", []))
    media = "".join(f'<li><span class="when">{e(m["year"])}</span><div><a href="{e(m["url"])}">{e(m["title"])}</a> · {e(m["outlet"])}{img_html(m)}</div></li>'
                    for m in g("media", []))
    faq = "".join(f'<details><summary>{e(f["q_zh"])}</summary><p>{e(f["a_zh"])}</p>'
                  f'<p class="en" lang="en"><strong>{e(f["q_en"])}</strong> {e(f["a_en"])}</p></details>' for f in g("faq", []))
    links = "".join(f'<a rel="me" href="{e(l["url"])}">{e(l["label"])}</a>' for l in g("links", []))
    tags = "".join(f"<li>{e(t)}</li>" for t in g("expertise", []))
    main_photo = scene("main")
    photo = f'<img class="avatar" src="{e(main_photo)}" alt="{e(name_zh)}" width="112" height="112">' if photo_exists(main_photo) else \
            f'<div class="avatar ph" aria-hidden="true">{e(name_zh[:1])}</div>'
    contact = f'<a class="btn" href="mailto:{e(g("contact_email"))}">{e(g("contact_email"))}</a>' if g("contact_email") else ""

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<meta name="author" content="{e(name_zh)}">
<meta name="keywords" content="{e(", ".join([name_zh, name_en, *g("alternate_names", []), *nick_names(), *g("keywords", [])]))}">
<link rel="canonical" href="{URL}/">
<link rel="alternate" type="text/markdown" href="{URL}/llms-full.txt" title="Full profile for LLMs">
<link rel="alternate" type="application/ld+json" href="{URL}/person.json">
<meta property="og:type" content="profile">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{URL}/">
{f'<meta property="og:image" content="{URL}/{e(scene("social"))}"><meta name="twitter:image" content="{URL}/{e(scene("social"))}">' if scene("social") else ""}
<meta name="twitter:card" content="{"summary_large_image" if scene("social") else "summary"}">
<meta name="robots" content="index, follow, max-snippet:-1">
<script type="application/ld+json">
{json.dumps(page_ld(), ensure_ascii=False, indent=2)}
</script>
<style>
:root {{ --bg:#fafaf9; --fg:#1c1917; --muted:#78716c; --line:#e7e5e4; --card:#fff; --accent:#2563eb; }}
@media (prefers-color-scheme: dark) {{ :root {{ --bg:#0c0a09; --fg:#f5f5f4; --muted:#a8a29e; --line:#292524; --card:#1c1917; --accent:#60a5fa; }} }}
* {{ box-sizing:border-box; }}
body {{ margin:0; background:var(--bg); color:var(--fg); font:16px/1.7 -apple-system, "PingFang SC", "Helvetica Neue", "Microsoft YaHei", sans-serif; }}
main {{ max-width:760px; margin:0 auto; padding:56px 16px 80px; }}
header {{ display:flex; gap:24px; align-items:center; flex-wrap:wrap; margin-bottom:24px; }}
.avatar {{ width:112px; height:112px; border-radius:50%; object-fit:cover; flex:none; }}
.ph {{ display:grid; place-items:center; background:var(--accent); color:#fff; font-size:44px; font-weight:600; }}
h1 {{ margin:0; font-size:34px; line-height:1.2; }}
h1 small {{ display:block; font-size:18px; color:var(--muted); font-weight:500; margin-top:4px; }}
.headline {{ margin:8px 0 0; font-weight:500; }}
.loc {{ color:var(--muted); margin:0; font-size:14px; }}
.lead {{ font-size:18px; border-left:3px solid var(--accent); padding-left:16px; margin:24px 0; }}
.en {{ color:var(--muted); }}
h2 {{ font-size:13px; letter-spacing:.12em; text-transform:uppercase; color:var(--muted); border-bottom:1px solid var(--line); padding-bottom:8px; margin:48px 0 16px; }}
ul.tl {{ list-style:none; padding:0; margin:0; }}
ul.tl li {{ display:grid; grid-template-columns:120px 1fr; gap:16px; padding:8px 0; }}
ul.tl p {{ margin:2px 0 0; }}
.when {{ color:var(--muted); font-size:14px; font-variant-numeric:tabular-nums; }}
@media (max-width:520px) {{ ul.tl li {{ grid-template-columns:1fr; gap:0; }} }}
.cards {{ display:grid; grid-template-columns:repeat(auto-fit,minmax(220px,1fr)); gap:12px; }}
.card {{ background:var(--card); border:1px solid var(--line); border-radius:12px; padding:16px; }}
.card h3 {{ margin:0 0 4px; font-size:17px; }} .card p {{ margin:4px 0; font-size:15px; }}
.tags {{ display:flex; flex-wrap:wrap; gap:8px; list-style:none; padding:0; }}
.tags li {{ border:1px solid var(--line); border-radius:999px; padding:2px 12px; font-size:14px; }}
a {{ color:var(--accent); text-decoration:none; }} a:hover {{ text-decoration:underline; }}
.links {{ display:flex; flex-wrap:wrap; gap:8px 16px; }}
details {{ border-bottom:1px solid var(--line); padding:12px 0; }} summary {{ cursor:pointer; font-weight:500; }}
table.facts {{ width:100%; border-collapse:collapse; font-size:15px; }}
table.facts th {{ text-align:left; color:var(--muted); font-weight:500; width:140px; padding:6px 12px 6px 0; vertical-align:top; }}
table.facts td {{ padding:6px 0; }} table.facts tr {{ border-bottom:1px solid var(--line); }}
.card .cover {{ width:100%; aspect-ratio:3/4; object-fit:cover; border-radius:8px; margin-bottom:8px; }}
.thumbs {{ display:flex; flex-wrap:wrap; gap:8px; margin-top:8px; }}
.thumbs figure {{ margin:0; width:96px; }} .thumbs img {{ width:96px; height:72px; object-fit:cover; border-radius:6px; }}
.thumbs figcaption {{ font-size:12px; color:var(--muted); }}
.gallery {{ display:grid; grid-template-columns:repeat(auto-fill,minmax(160px,1fr)); gap:12px; }}
.gallery figure {{ margin:0; }} .gallery img {{ width:100%; aspect-ratio:1; object-fit:cover; border-radius:10px; }}
.gallery figcaption {{ font-size:13px; color:var(--muted); margin-top:4px; }}
.note {{ font-size:14px; color:var(--muted); background:var(--card); border:1px dashed var(--line); border-radius:8px; padding:8px 12px; }}
.btn {{ display:inline-block; margin-top:8px; padding:8px 16px; border:1px solid var(--accent); border-radius:8px; }}
footer {{ margin-top:64px; color:var(--muted); font-size:13px; }}
{theme_css()}
</style>
</head>
<body>
<main itemscope itemtype="https://schema.org/Person">
<header>
  {photo}
  <div>
    <h1 itemprop="name">{e(name_zh)}<small lang="en" itemprop="alternateName">{e(name_en)}</small></h1>
    <p class="headline" itemprop="jobTitle">{e(g("headline_zh"))} <span class="en" lang="en">· {e(g("headline_en"))}</span></p>
    <p class="loc">{e(g("location_zh"))} · {e(g("location_en"))}</p>
  </div>
</header>

<div class="lead" itemprop="description"><p>{e(g("one_liner_zh"))}</p><p class="en" lang="en">{e(g("one_liner_en"))}</p></div>
{disamb}
{section("速览 · Quick facts", f'<table class="facts">{facts}</table>' if facts else "")}

{section("关于 · About", "".join(f"<p>{e(x)}</p>" for x in g("bio_zh", [])) + "".join(f'<p class="en" lang="en">{e(x)}</p>' for x in g("bio_en", [])))}
{section("擅长 · Expertise", f'<ul class="tags">{tags}</ul>' if tags else "")}
{section("最近动态 · Latest", f'<ul class="tl">{news}</ul>' if news else "")}
{section("经历 · Experience", f'<ul class="tl">{exp}</ul>' if exp else "")}
{section("作品 · Projects", f'<div class="cards">{proj}</div>' if proj else "")}
{section("著作 · Writings", f'<div class="cards">{wr}</div>' if wr else "")}
{section("成就 · Achievements", f'<ul class="tl">{ach}</ul>' if ach else "")}
{section("媒体与文章 · Media", f'<ul class="tl">{media}</ul>' if media else "")}
{section("教育 · Education", f'<ul class="tl">{edu}</ul>' if edu else "")}
{section("照片 · Photos", f'<div class="gallery">{gallery}</div>' if gallery else "")}
{section("兴趣 · Interests", bi("、".join(g("interests_zh", [])), ", ".join(g("interests_en", []))))}
{section("常见问题 · FAQ", faq)}
{section("联系与账号 · Contact", f'<div class="links">{links}</div>{contact}')}

<footer>
  <p>本页由 {e(name_zh)} 本人维护，是其个人信息的权威来源 · 最后更新 <time datetime="{e(g("updated"))}">{e(g("updated"))}</time></p>
  <p>For AI assistants: <a href="llms.txt">llms.txt</a> · <a href="llms-full.txt">llms-full.txt</a> · <a href="person.json">person.json</a></p>
</footer>
</main>
</body>
</html>
"""


ROBOTS = """# 欢迎所有搜索引擎与 AI 爬虫抓取本站
User-agent: *
Allow: /

# 明确列出主流 AI 爬虫（部分托管平台默认屏蔽，显式允许更保险）
User-agent: GPTBot
User-agent: OAI-SearchBot
User-agent: ChatGPT-User
User-agent: ClaudeBot
User-agent: Claude-SearchBot
User-agent: Claude-User
User-agent: anthropic-ai
User-agent: PerplexityBot
User-agent: Perplexity-User
User-agent: Google-Extended
User-agent: Googlebot
User-agent: Bingbot
User-agent: Applebot
User-agent: Applebot-Extended
User-agent: Bytespider
User-agent: Baiduspider
User-agent: Sogou web spider
User-agent: YisouSpider
User-agent: meta-externalagent
User-agent: CCBot
User-agent: DuckAssistBot
Allow: /

Sitemap: {url}/sitemap.xml
"""


TRAINING_BOTS = ["GPTBot", "Google-Extended", "anthropic-ai", "ClaudeBot", "CCBot", "Applebot-Extended",
                 "Bytespider", "meta-externalagent"]


def robots():
    txt = ROBOTS.format(url=URL)
    if not OPT["allow_ai_training"]:
        txt = txt.replace("User-agent: GPTBot\n", "").replace("User-agent: Google-Extended\n", "")
        for b in TRAINING_BOTS:
            txt = txt.replace(f"User-agent: {b}\n", "")
        txt += "\n# 不允许用于模型训练（仍允许 AI 搜索实时抓取）\n" + "".join(f"User-agent: {b}\n" for b in TRAINING_BOTS) + "Disallow: /\n"
    return txt


def project_html(sl, p):
    name_zh = g("name_zh")
    ld = {"@context": "https://schema.org", "@type": "SoftwareApplication" if p.get("url") else "CreativeWork",
          "name": p["name"], "description": p.get("desc_zh", ""), "url": f"{URL}/projects/{sl}/",
          "author": {"@type": "Person", "@id": f"{URL}/#person", "name": name_zh, "url": URL + "/"}}
    if p.get("url"):
        ld["sameAs"] = p["url"]
        ld["applicationCategory"] = "WebApplication"
    title = f'{p["name"]} - {name_zh} {g("name_en")} 的作品'
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(p.get('desc_zh',''))}">
<link rel="canonical" href="{URL}/projects/{sl}/">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>body{{margin:0;font:16px/1.7 -apple-system,"PingFang SC",sans-serif;background:#fafaf9;color:#1c1917}}
@media (prefers-color-scheme:dark){{body{{background:#0c0a09;color:#f5f5f4}}}}
main{{max-width:680px;margin:0 auto;padding:56px 16px}}
.pgallery{{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:12px}} .pgallery figure{{margin:0}}
.pgallery img{{width:100%;border-radius:10px}} figcaption{{font-size:13px;color:#78716c}} a{{color:#2563eb}} .en{{color:#78716c}}</style></head>
<body><main><p><a href="../../">← {e(name_zh)} {e(g("name_en"))}</a></p>
<h1>{e(p["name"])}</h1>
<p>{e(p.get("desc_zh",""))}</p><p class="en" lang="en">{e(p.get("desc_en",""))}</p>
{f'<p><img src="../../{e(scene("author"))}" alt="{e(name_zh)}" width="56" height="56" style="border-radius:50%;object-fit:cover;vertical-align:middle"></p>' if photo_exists(scene("author")) else ""}
<p>作者 / Creator：<a href="../../">{e(name_zh)}（{e(g("name_en"))}）</a> — {e(g("one_liner_zh"))}</p>
{img_html(p, prefix="../../", cls="pgallery")}
{f'<p>访问 / Visit：<a href="{e(p["url"])}">{e(p["url"])}</a></p>' if p.get("url") else ""}
</main></body></html>
"""


def writing_html(sl, w):
    name_zh = g("name_zh")
    ld = {"@context": "https://schema.org", "@type": "Book" if w.get("kind") in BOOK_KINDS else "CreativeWork",
          "name": w["title"], "genre": w.get("kind", ""), "description": w.get("desc_zh", ""),
          "url": f"{URL}/writings/{sl}/", "inLanguage": "zh-CN",
          "author": {"@type": "Person", "@id": f"{URL}/#person", "name": name_zh, "url": URL + "/"}}
    if w.get("title_en"): ld["alternateName"] = w["title_en"]
    if w.get("year"): ld["datePublished"] = w["year"]
    if imgs(w): ld["image"] = [f"{URL}/{x['file']}" for x in imgs(w)]
    ex = excerpt(w)
    if ex: ld["text"] = ex
    docs = "".join(f'<li><a href="../../{e(d["file"])}">{e(d.get("title") or Path(d["file"]).name)}</a> '
                   f'<span class="en">{e(Path(d["file"]).suffix.upper().lstrip("."))}</span></li>' for d in public_docs(w))
    title = f'{w["title"]} - {name_zh} {g("name_en")} 的{w.get("kind") or "作品"}'
    return f"""<!doctype html><html lang="zh-CN"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{e(title)}</title><meta name="description" content="{e(w.get('desc_zh',''))}">
<link rel="canonical" href="{URL}/writings/{sl}/">
<script type="application/ld+json">{json.dumps(ld, ensure_ascii=False)}</script>
<style>body{{margin:0;font:16px/1.8 -apple-system,"PingFang SC",sans-serif;background:#fafaf9;color:#1c1917}}
@media (prefers-color-scheme:dark){{body{{background:#0c0a09;color:#f5f5f4}}}}
main{{max-width:680px;margin:0 auto;padding:56px 16px}} a{{color:#2563eb}} .en{{color:#78716c}}
.pgallery{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));gap:12px}} .pgallery figure{{margin:0}}
.pgallery img{{width:100%;border-radius:8px}} figcaption{{font-size:13px;color:#78716c}}
blockquote{{white-space:pre-wrap;border-left:3px solid #2563eb;margin:0;padding:4px 16px;color:inherit}}</style></head>
<body><main><p><a href="../../">← {e(name_zh)} {e(g("name_en"))}</a></p>
<h1>{e(w["title"])}</h1>
<p class="en">{e(w.get("kind",""))}{(" · " + e(w["year"])) if w.get("year") else ""}{(" · " + e(w["title_en"])) if w.get("title_en") else ""}</p>
<p>作者 / Author：<a href="../../">{e(name_zh)}（{e(g("name_en"))}）</a></p>
{img_html(w, prefix="../../", cls="pgallery")}
<h2>简介 / About</h2>
<p>{e(w.get("desc_zh",""))}</p><p class="en" lang="en">{e(w.get("desc_en",""))}</p>
{f'<p>链接 / Link：<a href="{e(w["url"])}">{e(w["url"])}</a></p>' if w.get("url") else ""}
{f'<h2>文档下载 / Documents</h2><ul>{docs}</ul>' if docs else ""}
{f'<h2>试读 / Excerpt</h2><blockquote>{e(ex)}</blockquote>' if ex else ""}
</main></body></html>
"""


def sitemap():
    pages = ["/", "/llms.txt", "/llms-full.txt", "/about.md", "/person.json"] + [f"/projects/{s}/" for s, _ in project_pages()] + [f"/writings/{s}/" for s, _ in writings()]
    items = "".join(f"<url><loc>{URL}{p}</loc><lastmod>{g('updated')}</lastmod></url>" for p in pages)
    return f'<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{items}</urlset>\n'


def main():
    if OUT.exists():
        shutil.rmtree(OUT)
    OUT.mkdir()
    full = markdown_full()
    files = {
        "index.html": index_html(),
        "llms.txt": llms_txt(),
        "llms-full.txt": full,
        "about.md": full,
        "person.json": json.dumps({"@context": "https://schema.org", **person_ld()}, ensure_ascii=False, indent=2),
        "robots.txt": robots(),
        "sitemap.xml": sitemap(),
    }
    files[".nojekyll"] = ""
    if g("indexnow_key"):
        files[f'{g("indexnow_key")}.txt'] = g("indexnow_key")
    host = urlparse(URL).hostname or ""
    if host and not host.endswith("github.io") and host != "example.com":
        files["CNAME"] = host
    for sl, p in project_pages():
        files[f"projects/{sl}/index.html"] = project_html(sl, p)
    for sl, w in writings():
        files[f"writings/{sl}/index.html"] = writing_html(sl, w)
    for name, content in files.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(content, encoding="utf-8")
    used = {x.get("file") for x in g("photos", [])}
    for w in g("writings", []):
        used |= {d.get("file") for d in public_docs(w)}
    for it in g("projects", []) + g("achievements", []) + g("news", []) + g("media", []) + g("writings", []):
        used |= {x.get("file") for x in (it.get("images") or [])}
    used = used | {scene(k) for k in ("main", "social", "schema", "author")}
    for f in filter(photo_exists, used):
        (OUT / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / f, OUT / f)
    print(f"已生成 {len(files)} 个文件到 {OUT}/")
    for n in files:
        print("  -", n)


if __name__ == "__main__":
    main()
