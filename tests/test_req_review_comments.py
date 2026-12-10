from __future__ import annotations

import json
import unittest

from review_js_support import NEEDS_NODE, js_function, run_node

COMMENT_FUNCTIONS = "\n".join(
    js_function(name)
    for name in (
        "escapeHtml",
        "commentInline",
        "renderCommentMarkdown",
        "localTimestamp",
        "displayTimestamp",
        "reviewerColor",
    )
)


def run(code: str, env: dict[str, str] | None = None) -> str:
    return run_node(COMMENT_FUNCTIONS + "\n" + code, env)


@NEEDS_NODE
class CommentMarkdownTests(unittest.TestCase):
    def test_supported_constructs_render(self) -> None:
        run(r"""
assert.equal(renderCommentMarkdown("**b** and __c__"),"<p><strong>b</strong> and <strong>c</strong></p>");
assert.equal(renderCommentMarkdown("*i* and _j_"),"<p><em>i</em> and <em>j</em></p>");
assert.equal(renderCommentMarkdown("use `x<y`"),"<p>use <code>x&lt;y</code></p>");
assert.equal(renderCommentMarkdown("- a\n- b"),"<ul><li>a</li><li>b</li></ul>");
assert.equal(renderCommentMarkdown("1. a\n2) b"),"<ol><li>a</li><li>b</li></ol>");
assert.equal(renderCommentMarkdown("> quoted"),"<blockquote>quoted</blockquote>");
assert.equal(renderCommentMarkdown("# Title"),"<h3>Title</h3>");
assert.equal(renderCommentMarkdown("```\n<b>\n```"),"<pre><code>&lt;b&gt;</code></pre>");
assert.equal(renderCommentMarkdown("a\nb"),"<p>a<br>b</p>");
""")

    def test_only_http_https_and_mailto_links_are_live(self) -> None:
        run(r"""
const link=url=>renderCommentMarkdown(`[t](${url})`);
for(const url of ["http://x.test/a","https://x.test","HTTPS://X.TEST","mailto:a@b.test"])
  assert.equal(link(url),`<p><a href="${url}">t</a></p>`,url);
for(const url of ["javascript:alert(1)","data:text/html,x","file:///etc/passwd","//host/x","vbscript:x"])
  assert.ok(!link(url).includes("<a "),url);
assert.equal(link("javascript:alert(1)"),"<p>t (javascript:alert(1))</p>");
""")

    def test_image_syntax_stays_inert_literal_text(self) -> None:
        run(r"""
const html=text=>renderCommentMarkdown(text);
assert.equal(html("![alt](https://x.test/a.png)"),"<p>![alt](https://x.test/a.png)</p>");
assert.equal(html("Plain ![alt](http://x.test/a.png) end"),"<p>Plain ![alt](http://x.test/a.png) end</p>");
assert.equal(html("![](https://x.test/a_b_c.png)"),"<p>![](https://x.test/a_b_c.png)</p>");
assert.equal(html("![<b>](javascript:x)"),"<p>![&lt;b&gt;](javascript:x)</p>");
assert.equal(html("![a](u) and [t](https://x.test)"),'<p>![a](u) and <a href="https://x.test">t</a></p>');
assert.equal(html("[![a](https://x.test/i.png)](https://x.test/p)"),'<p><a href="https://x.test/p">![a](https://x.test/i.png)</a></p>');
assert.equal(html("- ![a](https://x.test/i.png)"),"<ul><li>![a](https://x.test/i.png)</li></ul>");
for(const text of ["![a](https://x.test/i.png)","[![a](https://x.test/i.png)](https://x.test/p)"])
  assert.ok(!/<img|<a [^>]*i\.png/.test(html(text)),text);
""")

    def test_markup_and_attribute_injection_stay_inert(self) -> None:
        run(r"""
const hostile=[
  "<script>alert(1)</script>","<img src=x onerror=alert(1)>","<b onclick=x>y</b>",
  "[a](https://x\"onmouseover=\"alert(1))","`<script>`","```\n<script>\n```",
  "# <script>","> <script>","- <script>"];
for(const text of hostile){
  const html=renderCommentMarkdown(text);
  assert.ok(!/<(script|img|b)[\s>]/.test(html),text+" -> "+html);
  for(const tag of html.match(/<a [^>]*>/g)??[])assert.match(tag,/^<a href="[^"]*">$/,text);
}
const attr=renderCommentMarkdown('[a](https://x"onmouseover="alert(1))');
assert.equal(attr,'<p><a href="https://x&quot;onmouseover=&quot;alert(1)">a</a></p>');
""")


@NEEDS_NODE
class CommentTimestampTests(unittest.TestCase):
    def stored(self, tz: str, at: str) -> str:
        return run(
            "const Real=Date;globalThis.Date=class extends Real{constructor(...a)"
            f'{{super(...(a.length?a:["{at}"]));}}}};'
            "process.stdout.write(localTimestamp());",
            {"TZ": tz},
        )

    def test_stored_timestamp_carries_seconds_and_offset(self) -> None:
        self.assertEqual(
            self.stored("Asia/Kolkata", "2026-01-15T10:00:05Z"),
            "2026-01-15T15:30:05+05:30",
        )
        self.assertEqual(
            self.stored("America/New_York", "2026-01-15T10:00:05Z"),
            "2026-01-15T05:00:05-05:00",
        )
        self.assertEqual(
            self.stored("UTC", "2026-07-01T00:00:00Z"), "2026-07-01T00:00:00+00:00"
        )

    def test_offset_follows_daylight_saving(self) -> None:
        self.assertEqual(
            self.stored("America/New_York", "2026-07-01T12:00:00Z"),
            "2026-07-01T08:00:00-04:00",
        )

    def test_display_converts_a_stored_value_to_local_time(self) -> None:
        out = run(
            'process.stdout.write(displayTimestamp("2026-01-15T15:30:05+05:30")'
            '+"|"+displayTimestamp("not a date"));',
            {"TZ": "America/New_York"},
        )
        self.assertEqual(out, "2026-01-15 05:00:05|not a date")


@NEEDS_NODE
class ReviewerColorTests(unittest.TestCase):
    def test_colour_is_stable_case_insensitive_and_varies_by_initials(self) -> None:
        colours = json.loads(
            run(
                'process.stdout.write(JSON.stringify(["PN","pn","PN","AB","QZ","XY"]'
                ".map(reviewerColor)));"
            )
        )
        self.assertEqual(colours[0], colours[1])
        self.assertEqual(colours[0], colours[2])
        self.assertEqual(len(set(colours)), 4)
        for colour in colours:
            self.assertRegex(colour, r"^hsl\(\d{1,3} 68% 48%\)$")


if __name__ == "__main__":
    unittest.main()
