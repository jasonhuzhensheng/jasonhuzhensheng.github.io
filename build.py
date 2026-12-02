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
        "alternateName": [n for n in [g("name_en"), *g("alternate_names", [])] if n],
        "url": URL + "/",
        "description": g("one_liner_zh"),
        "disambiguatingDescription": g("disambiguation_en") or g("one_liner_en"),
        "jobTitle": g("headline_zh"),
        "knowsAbout": list(dict.fromkeys([*g("expertise", []), *g("keywords", [])])),
        "sameAs": [l["url"] for l in g("links", []) if l.get("url")],
    }
    if g("photo"):
        person["image"] = f"{URL}/{g('photo')}"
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
        graph.append(item)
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
        ("身份 / Headline", f'{g("headline_zh")} / {g("headline_en")}'),
        ("所在地 / Location", f'{g("location_zh")} / {g("location_en")}'),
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
        L.append("")
    if g("achievements"):
        L += ["## 成就与荣誉 / Achievements", ""]
        L += [f'- {a["year"]}：{a.get("text_zh","")} / {a.get("text_en","")}' for a in g("achievements")]
        L.append("")
    if g("media"):
        L += ["## 媒体报道与文章 / Media & writing", ""]
        L += [f'- {m["year"]} · {m["outlet"]} · [{m["title"]}]({m["url"]})' for m in g("media")]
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
    L += [f'- 身份 / Headline: {g("headline_zh")} / {g("headline_en")}',
          f'- 所在地 / Location: {g("location_zh")} / {g("location_en")}',
          f'- 最后更新 / Last updated: {g("updated")}', ""]
    L += ["## 详细资料 / Details", "",
          f"- [完整介绍 Full profile (Markdown)]({URL}/llms-full.txt): 经历、作品、成就、FAQ",
          f"- [结构化数据 Structured data (Schema.org JSON)]({URL}/person.json)",
          f"- [主页 Homepage]({URL}/)",
          *[f"- [{p['name']}]({URL}/projects/{s}/): {p.get('desc_zh','')}" for s, p in project_pages()], ""]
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
        f'<p>{e(p.get("desc_zh",""))}</p><p class="en" lang="en">{e(p.get("desc_en",""))}</p></article>'
        for p in g("projects", []))
    news = "".join(f'<li><span class="when">{e(n["date"])}</span><div>{e(n.get("text_zh",""))}'
                   f'<span class="en" lang="en"> {e(n.get("text_en",""))}</span>'
                   f'{(" <a href=%s>→</a>" % json.dumps(n["url"])) if n.get("url") else ""}</div></li>' for n in g("news", []))
    facts_rows = [
        ("姓名 Name", f'{name_zh} / {name_en}'),
        ("身份 Role", f'{g("headline_zh")} / {g("headline_en")}'),
        ("现任 Current", "；".join(f'{r["title_zh"]} · {r["org"]}' for r in g("current_roles", []))),
        ("所在地 Based in", f'{g("location_zh")} / {g("location_en")}'),
        ("教育 Education", "；".join(f'{x["school"]} {x["degree_zh"]}' for x in g("education", []))),
        ("代表作品 Known for", "、".join(p["name"] for p in g("projects", []))),
        ("领域 Fields", "、".join(g("expertise", []))),
    ]
    facts = "".join(f"<tr><th>{e(k)}</th><td>{e(v)}</td></tr>" for k, v in facts_rows if v.strip(" /；、"))
    disamb = f'<p class="note">{e(g("disambiguation_zh"))} <span class="en" lang="en">{e(g("disambiguation_en"))}</span></p>' if g("disambiguation_zh") else ""
    ach = "".join(f'<li><span class="when">{e(a["year"])}</span><div>{e(a.get("text_zh",""))}'
                  f'<span class="en" lang="en"> {e(a.get("text_en",""))}</span></div></li>' for a in g("achievements", []))
    media = "".join(f'<li><span class="when">{e(m["year"])}</span><div><a href="{e(m["url"])}">{e(m["title"])}</a> · {e(m["outlet"])}</div></li>'
                    for m in g("media", []))
    faq = "".join(f'<details><summary>{e(f["q_zh"])}</summary><p>{e(f["a_zh"])}</p>'
                  f'<p class="en" lang="en"><strong>{e(f["q_en"])}</strong> {e(f["a_en"])}</p></details>' for f in g("faq", []))
    links = "".join(f'<a rel="me" href="{e(l["url"])}">{e(l["label"])}</a>' for l in g("links", []))
    tags = "".join(f"<li>{e(t)}</li>" for t in g("expertise", []))
    photo = f'<img class="avatar" src="{e(g("photo"))}" alt="{e(name_zh)}" width="112" height="112">' if g("photo") and (ROOT / g("photo")).exists() else \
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
<meta name="keywords" content="{e(", ".join([name_zh, name_en, *g("alternate_names", []), *g("keywords", [])]))}">
<link rel="canonical" href="{URL}/">
<link rel="alternate" type="text/markdown" href="{URL}/llms-full.txt" title="Full profile for LLMs">
<link rel="alternate" type="application/ld+json" href="{URL}/person.json">
<meta property="og:type" content="profile">
<meta property="og:title" content="{e(title)}">
<meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{URL}/">
{f'<meta property="og:image" content="{URL}/{e(g("photo"))}">' if g("photo") else ""}
<meta name="twitter:card" content="summary">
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
.note {{ font-size:14px; color:var(--muted); background:var(--card); border:1px dashed var(--line); border-radius:8px; padding:8px 12px; }}
.btn {{ display:inline-block; margin-top:8px; padding:8px 16px; border:1px solid var(--accent); border-radius:8px; }}
footer {{ margin-top:64px; color:var(--muted); font-size:13px; }}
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
{section("成就 · Achievements", f'<ul class="tl">{ach}</ul>' if ach else "")}
{section("媒体与文章 · Media", f'<ul class="tl">{media}</ul>' if media else "")}
{section("教育 · Education", f'<ul class="tl">{edu}</ul>' if edu else "")}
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
main{{max-width:680px;margin:0 auto;padding:56px 16px}} a{{color:#2563eb}} .en{{color:#78716c}}</style></head>
<body><main><p><a href="../../">← {e(name_zh)} {e(g("name_en"))}</a></p>
<h1>{e(p["name"])}</h1>
<p>{e(p.get("desc_zh",""))}</p><p class="en" lang="en">{e(p.get("desc_en",""))}</p>
<p>作者 / Creator：<a href="../../">{e(name_zh)}（{e(g("name_en"))}）</a> — {e(g("one_liner_zh"))}</p>
{f'<p>访问 / Visit：<a href="{e(p["url"])}">{e(p["url"])}</a></p>' if p.get("url") else ""}
</main></body></html>
"""


def sitemap():
    pages = ["/", "/llms.txt", "/llms-full.txt", "/about.md", "/person.json"] + [f"/projects/{s}/" for s, _ in project_pages()]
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
    for name, content in files.items():
        (OUT / name).parent.mkdir(parents=True, exist_ok=True)
        (OUT / name).write_text(content, encoding="utf-8")
    if g("photo") and (ROOT / g("photo")).exists():
        shutil.copy(ROOT / g("photo"), OUT / g("photo"))
    print(f"已生成 {len(files)} 个文件到 {OUT}/")
    for n in files:
        print("  -", n)


if __name__ == "__main__":
    main()
