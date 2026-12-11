from __future__ import annotations

import shutil
import subprocess
import unittest

from reqtable.html_report import RENDER_JS, WORD_DIFF_JS

FAKE_DOM = r"""
const entities={"&amp;":"&","&lt;":"<","&gt;":">","&quot;":'"',"&#39;":"'"};
class FakeText{
  constructor(data,owner){this.data=data;this.owner=owner;}
  replaceWith(content){
    const at=this.owner.indexOf(this);
    for(const item of content.items)if(item instanceof FakeText)item.owner=this.owner;
    const next=this.owner.slice(0,at).concat(content.items,this.owner.slice(at+1));
    this.owner.length=0;
    for(const item of next)this.owner.push(item);
  }
}
class FakeTemplate{
  constructor(){this.content={items:[]};}
  set innerHTML(html){
    const items=[];
    for(const part of html.split(/(<[^>]*>)/)){
      if(!part)continue;
      items.push(part.startsWith("<")?part:new FakeText(part.replace(/&(?:amp|lt|gt|quot|#39);/g,m=>entities[m]),items));
    }
    this.content={items};
  }
  get innerHTML(){
    return this.content.items.map(item=>item instanceof FakeText?item.data.replace(/&/g,"&amp;").replace(/</g,"&lt;").replace(/>/g,"&gt;"):item).join("");
  }
}
const NodeFilter={SHOW_TEXT:4};
const document={
  createElement:()=>new FakeTemplate(),
  createTreeWalker:content=>{
    const texts=content.items.filter(item=>item instanceof FakeText);
    return {nextNode:()=>texts.shift()??null};
  },
};
"""

PRELUDE = r"""
const classes=html=>[...html.matchAll(/<div class="diff-line ([a-z]+)-line">(.*?)<\/div>/g)].map(m=>[m[1],m[2].replace(/^<span class="sr-only">[^<]*<\/span>/,"")]);
"""


@unittest.skipUnless(
    shutil.which("node"), "Node is needed to exercise the report's JavaScript"
)
class RendererTests(unittest.TestCase):
    def run_js(self, assertions):
        subprocess.run(
            ["node"],
            input='const assert=require("node:assert/strict");\n'
            + FAKE_DOM
            + WORD_DIFF_JS
            + RENDER_JS
            + PRELUDE
            + assertions,
            text=True,
            check=True,
        )


class MarkdownTests(RendererTests):
    def test_every_supported_construct_renders_semantic_html(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("one\ntwo\n\nthree"),"<p>one<br>two</p><p>three</p>");
assert.equal(md("- a\n- b"),"<ul><li>a</li><li>b</li></ul>");
assert.equal(md("1. a\n2) b"),"<ol><li>a</li><li>b</li></ol>");
assert.equal(md("*em* and _em_"),"<p><em>em</em> and <em>em</em></p>");
assert.equal(md("**strong** and __strong__"),"<p><strong>strong</strong> and <strong>strong</strong></p>");
assert.equal(md("use `code` here"),"<p>use <code>code</code> here</p>");
assert.equal(md("```\nlet a = 1;\n```"),"<pre><code>let a = 1;</code></pre>");
assert.equal(md("# Title"),"<h3>Title</h3>");
assert.equal(md("> quoted\n> twice"),"<blockquote>quoted<br>twice</blockquote>");
assert.equal(md("[site](https://example.com/a)"),'<p><a href="https://example.com/a">site</a></p>');
""")

    def test_links_are_limited_to_http_https_and_mailto(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
for(const url of ["https://a.example/x","http://a.example/x","mailto:me@a.example","HTTPS://A.EXAMPLE"])
  assert.match(md(`[go](${url})`),/<a href="/,url);
for(const url of ["javascript:alert(1)","JavaScript:alert(1)","data:text/html,hi","file:///etc/passwd","ftp://a.example","vbscript:x","//a.example"]){
  const html=md(`[go](${url})`);
  assert.doesNotMatch(html,/<a /,url);
  assert.equal(html,`<p>go (${escapeHtml(url)})</p>`);
}
""")

    def test_source_text_and_attributes_are_escaped(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("<script>alert(1)</script>"),"<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>");
assert.equal(md("<img src=x onerror=alert(1)>"),"<p>&lt;img src=x onerror=alert(1)&gt;</p>");
assert.equal(md("# <b>x</b>"),"<h3>&lt;b&gt;x&lt;/b&gt;</h3>");
assert.equal(md("- <i>x</i>"),"<ul><li>&lt;i&gt;x&lt;/i&gt;</li></ul>");
assert.equal(md("> <u>x</u>"),"<blockquote>&lt;u&gt;x&lt;/u&gt;</blockquote>");
assert.equal(md("`<b>`"),"<p><code>&lt;b&gt;</code></p>");
assert.equal(md("```\n<b>x</b> & y\n```"),"<pre><code>&lt;b&gt;x&lt;/b&gt; &amp; y</code></pre>");
assert.equal(md('[<b>x</b>](https://a.example/"onmouseover="alert(1))'),
  '<p><a href="https://a.example/&quot;onmouseover=&quot;alert(1)">&lt;b&gt;x&lt;/b&gt;</a></p>');
""")


class PlainTextMarkdownTests(RendererTests):
    def test_intraword_underscores_are_not_emphasis(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("Use MAX_RETRY_COUNT"),"<p>Use MAX_RETRY_COUNT</p>");
assert.equal(md("https://x.org/a_b_c"),"<p>https://x.org/a_b_c</p>");
assert.equal(md("a _word_ b"),"<p>a <em>word</em> b</p>");
assert.equal(md("(_word_)"),"<p>(<em>word</em>)</p>");
""")

    def test_star_emphasis_needs_non_space_inside_the_delimiters(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("a * b * c"),"<p>a * b * c</p>");
assert.equal(md("file*.txt and *.log"),"<p>file*.txt and *.log</p>");
assert.equal(md("*word* and **word**"),"<p><em>word</em> and <strong>word</strong></p>");
""")

    def test_blockquote_needs_a_space_or_end_of_line_after_the_marker(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md(">= 5 mm"),"<p>&gt;= 5 mm</p>");
assert.equal(md("> quoted"),"<blockquote>quoted</blockquote>");
assert.equal(md(">\n> x"),"<blockquote><br>x</blockquote>");
""")

    def test_ordered_list_keeps_its_first_number(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("5. Do X\n6. Do Y"),'<ol start="5"><li>Do X</li><li>Do Y</li></ol>');
assert.equal(md("1. a\n2. b"),"<ol><li>a</li><li>b</li></ol>");
""")

    def test_link_urls_keep_balanced_parentheses(self):
        self.run_js(r"""
const md=renderCommentMarkdown;
assert.equal(md("[wiki](https://en.wikipedia.org/wiki/Foo_(bar))"),
  '<p><a href="https://en.wikipedia.org/wiki/Foo_(bar)">wiki</a></p>');
assert.equal(md("([a](https://x.org/a))"),'<p>(<a href="https://x.org/a">a</a>)</p>');
assert.equal(md("[go](javascript:alert(1))"),"<p>go (javascript:alert(1))</p>");
""")


class BrowserDiffTests(RendererTests):
    def test_a_modified_line_marks_the_changed_words_on_both_sides(self):
        self.run_js(r"""
const diff=browserDiff("The system shall log events.","The system shall store events.");
assert.equal(diff.oldHtml,'<div class="diff-line removed-line"><span class="sr-only">Old: </span>The system shall <span class="diff-word removed-word">log</span> events.</div>');
assert.equal(diff.newHtml,'<div class="diff-line added-line"><span class="sr-only">New: </span>The system shall <span class="diff-word added-word">store</span> events.</div>');
assert.equal(diff.unifiedHtml,diff.oldHtml+diff.newHtml);
""")

    def test_unchanged_lines_are_context_and_new_lines_are_added(self):
        self.run_js(r"""
const diff=browserDiff("a\nb","a\nb\nc");
assert.deepEqual(classes(diff.oldHtml),[["context","a"],["context","b"]]);
assert.deepEqual(classes(diff.newHtml),[["context","a"],["context","b"],["added","c"]]);
assert.deepEqual(classes(diff.unifiedHtml),[["context","a"],["context","b"],["added","c"]]);
const shorter=browserDiff("a\nb\nc","a\nb");
assert.deepEqual(classes(shorter.oldHtml),[["context","a"],["context","b"],["removed","c"]]);
assert.deepEqual(classes(shorter.newHtml),[["context","a"],["context","b"]]);
""")

    def test_an_inserted_line_does_not_mark_the_lines_after_it_changed(self):
        self.run_js(r"""
const diff=browserDiff("a\nb","a\nX\nb");
assert.deepEqual(classes(diff.oldHtml),[["context","a"],["context","b"]]);
assert.deepEqual(classes(diff.newHtml),[["context","a"],["added","X"],["context","b"]]);
assert.deepEqual(classes(diff.unifiedHtml),[["context","a"],["added","X"],["context","b"]]);
""")

    def test_a_removed_line_does_not_mark_the_lines_after_it_changed(self):
        self.run_js(r"""
const diff=browserDiff("a\nX\nb","a\nb");
assert.deepEqual(classes(diff.oldHtml),[["context","a"],["removed","X"],["context","b"]]);
assert.deepEqual(classes(diff.newHtml),[["context","a"],["context","b"]]);
assert.deepEqual(classes(diff.unifiedHtml),[["context","a"],["removed","X"],["context","b"]]);
""")

    def test_a_modified_line_between_unchanged_lines_is_the_only_pair(self):
        self.run_js(r"""
const diff=browserDiff("a\nold word\nc","a\nnew word\nc");
assert.deepEqual(classes(diff.unifiedHtml).map(([kind])=>kind),["context","removed","added","context"]);
assert.match(diff.oldHtml,/<span class="diff-word removed-word">old<\/span> word/);
assert.match(diff.newHtml,/<span class="diff-word added-word">new<\/span> word/);
""")

    def test_a_modified_line_next_to_an_insertion_pairs_by_position_in_the_block(self):
        self.run_js(r"""
const diff=browserDiff("a\nold\nz","a\nnew\nextra\nz");
assert.deepEqual(classes(diff.unifiedHtml).map(([kind])=>kind),["context","removed","added","added","context"]);
assert.deepEqual(classes(diff.newHtml).slice(1,3).map(([,text])=>text.replace(/<[^>]*>/g,"")),["new","extra"]);
""")

    def test_one_sided_cells_show_no_empty_counterpart(self):
        self.run_js(r"""
const added=browserDiff("","one\ntwo"),removed=browserDiff("one\ntwo","");
assert.equal(added.oldHtml,"");
assert.deepEqual(classes(added.newHtml),[["added","one"],["added","two"]]);
assert.equal(added.unifiedHtml,added.newHtml);
assert.equal(removed.newHtml,"");
assert.deepEqual(classes(removed.oldHtml),[["removed","one"],["removed","two"]]);
assert.equal(removed.unifiedHtml,removed.oldHtml);
""")

    def test_source_text_is_escaped_in_every_line_kind(self):
        self.run_js(r"""
const diff=browserDiff("<b>same</b>\n<i>old</i>\n<u>gone</u>","<b>same</b>\n<i>new</i>\n<s>added</s>");
for(const html of [diff.oldHtml,diff.newHtml,diff.unifiedHtml])assert.doesNotMatch(html,/<(?:b|i|u|s)>/);
const text=diff.unifiedHtml.replace(/<span class="sr-only">[^<]*<\/span>/g,"").replace(/<[^>]*>/g,"");
for(const escaped of ["&lt;b&gt;same&lt;/b&gt;","&lt;u&gt;gone&lt;/u&gt;","&lt;s&gt;added&lt;/s&gt;"])assert.ok(text.includes(escaped),escaped);
assert.equal(browserDiff("","<script>").newHtml,'<div class="diff-line added-line"><span class="sr-only">New: </span>&lt;script&gt;</div>');
""")


class MarkdownDiffTests(RendererTests):
    def test_changed_words_are_marked_inside_the_rendered_markup(self):
        self.run_js(r"""
const diff=markdownDiff("The **system** shall log events.","The **system** shall store events.");
assert.equal(diff.oldHtml,'<div class="diff-line removed-line"><span class="sr-only">Old: </span><p>The <strong>system</strong> shall <span class="diff-word removed-word">log</span> events.</p></div>');
assert.equal(diff.newHtml,'<div class="diff-line added-line"><span class="sr-only">New: </span><p>The <strong>system</strong> shall <span class="diff-word added-word">store</span> events.</p></div>');
assert.equal(diff.unifiedHtml,diff.oldHtml+diff.newHtml);
""")

    def test_one_sided_cells_show_no_empty_counterpart(self):
        self.run_js(r"""
const added=markdownDiff("","- one"),removed=markdownDiff("- one","");
assert.equal(added.oldHtml,"");
assert.equal(added.unifiedHtml,added.newHtml);
assert.doesNotMatch(added.unifiedHtml,/removed-line/);
assert.equal(removed.newHtml,"");
assert.equal(removed.unifiedHtml,removed.oldHtml);
assert.doesNotMatch(removed.unifiedHtml,/added-line/);
""")

    def test_unsafe_markup_stays_inert_in_a_diff(self):
        self.run_js(r"""
const diff=markdownDiff("<img src=x onerror=alert(1)> old","<img src=x onerror=alert(1)> new [go](javascript:alert(1))");
for(const html of [diff.oldHtml,diff.newHtml])assert.doesNotMatch(html,/<img|<a /);
assert.match(diff.newHtml,/&lt;img src=x onerror=alert\(1\)&gt;/);
""")

    def test_a_large_changed_cell_keeps_all_of_both_versions(self):
        self.run_js(r"""
const words=prefix=>Array.from({length:1200},(_,i)=>`${prefix}${i}`).join(" ");
const oldText=`**${words("old")}** <script>`,newText=`_${words("new")}_ <script>`;
const diff=markdownDiff(oldText,newText);
const text=html=>html.replace(/<span class="sr-only">[^<]*<\/span>/g,"").replace(/<[^>]*>/g,"");
assert.equal(text(diff.oldHtml),words("old")+" &lt;script&gt;");
assert.equal(text(diff.newHtml),words("new")+" &lt;script&gt;");
assert.match(diff.oldHtml,/<strong>/);
assert.match(diff.newHtml,/<em>/);
assert.doesNotMatch(diff.unifiedHtml,/<script>/);
""")

    def test_a_cell_with_a_huge_number_of_words_still_diffs(self):
        self.run_js(r"""
const words=prefix=>Array.from({length:150000},(_,i)=>`${prefix}${i}`).join(" ");
const diff=markdownDiff(words("old"),words("new"));
assert.match(diff.oldHtml,/old149999/);
assert.match(diff.newHtml,/new149999/);
""")


if __name__ == "__main__":
    unittest.main()
