"""Run: python scripts/test_render_cards.py"""
from render_readme_cards import mix, pick_links, rich, text_on

assert mix("#000000", "#ffffff", 0.5) == "#808080"
assert text_on("#ffc81a") == "#111111" and text_on("#4c82ff") == "#ffffff"
assert rich("a <b> *c*") == 'a &lt;b&gt; <tspan font-style="italic">c</tspan>'

socials = [
    {"provider": "generic", "url": "https://leetcode.com/u"},
    {"provider": "instagram", "url": "https://www.instagram.com/u"},
]
links = pick_links({"email": "a@b.c", "links": {"instagram": "", "blog": "https://x.y"}}, "u", "https://www.u.dev", socials)
assert list(links) == ["u.dev", "leetcode", "github", "blog", "a@b.c"], links
assert links["a@b.c"] == "mailto:a@b.c"
assert list(pick_links({}, "u", "https://github.com/u", [])) == ["github"]
print("ok")
