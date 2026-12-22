// 日志渲染回归测试：与 shell 终端输出保持一致，且不能引入 XSS。
// CI 中先由 esbuild 把 src/utils/logHighlight.js 打包成 /tmp/logHighlight.cjs 再运行本文件。
const assert = require('node:assert')
const { highlightLine, escapeHtml } = require(process.env.LOG_HIGHLIGHT_MODULE || '/tmp/logHighlight.cjs')

// 把渲染用的 HTML 还原成用户实际看到的纯文本
const decode = (html) => html
  .replace(/<[^>]*>/g, '')
  .replace(/&quot;/g, '"')
  .replace(/&#39;|&#x27;/g, "'")
  .replace(/&lt;/g, '<')
  .replace(/&gt;/g, '>')
  .replace(/&amp;/g, '&')

// 普通样本：输出里不该出现"实体又被转义"的 &amp;quot; 之类
const normalSamples = [
  '2026-12-22 17:01:42.367 INFO [chatSavePool2] - {"orgCode":"t-e3gc5s3ay6","userId":1}',
  '2026-12-22 17:01:36.270 INFO  [http-nio-8080-50] c.m.p.a.e.s.impl.ChatESServiceImpl - [TxId :  ,  SpanId : , TraceId: ] - [[{"agentId":"c0e9bddc0ee44dab9a4ac1721662f815","chatId":"f"}]',
  "double \"quotes\" <angle> & ampersand 'single' `backtick` $HOME",
  'SWITCH(chatNode_9pxNuqyg)).id("answerNode_tyn4sqGq").i',
  // ANSI 颜色码终端不显示，页面也不应出现控制符
  '\x1b[32mGREEN\x1b[0m normal \x1b[1;31mRED\x1b[0m'
]
// 日志里本来就写着 &quot; 时，终端显示 &quot;，页面也必须显示 &quot;
// （正确做法是把 & 转成 &amp;，所以不能用"无 &amp;quot;"这种粗暴断言）
const entitySamples = ['literal entity &quot; &amp; &lt; &gt;']

for (const text of normalSamples) {
  const out = highlightLine(text, {})
  assert.ok(!/&amp;(?:quot|lt|gt|amp|#39|#x27)/.test(out),
    '二次转义（实体被当字面文本显示）: ' + out)
  assert.ok(!/[\x00-\x08\x0b\x0c\x0e-\x1f]/.test(out), '残留控制字符: ' + out)
  assert.strictEqual(decode(out), text.replace(/\x1b\[[0-9;]*m/g, ''),
    '渲染文本与终端不一致: ' + JSON.stringify(text))
}
for (const text of entitySamples) {
  assert.strictEqual(decode(highlightLine(text, {})), text,
    '字面实体被改变: ' + JSON.stringify(text))
}

// XSS：不可信日志不能变成真实标签
const evil = '<img src=x onerror=alert(1)> "quoted" <script>alert(2)</script>'
const evilOut = highlightLine(evil, {})
const tags = [...evilOut.matchAll(/<[^>]*>/g)].map((m) => m[0])
assert.ok(tags.every((t) => /^<\/?(?:span|mark)\b/i.test(t)),
  '产生了白名单外的标签: ' + tags.join(' '))
assert.strictEqual(decode(evilOut), evil)

// 过滤关键词在编码后的文本上也要能命中引号等特殊字符
const marked = highlightLine('a "b" ERROR here', { keyword: '"' })
assert.ok(/<mark class="keyword-highlight">/.test(marked), '关键词高亮未命中: ' + marked)
assert.ok(!/&amp;quot/.test(marked), '关键词高亮触发了二次转义: ' + marked)

// 关闭高亮时的单次转义
assert.strictEqual(escapeHtml('"'), '&quot;')
assert.strictEqual(escapeHtml('<'), '&lt;')
assert.strictEqual(escapeHtml('&'), '&amp;')

console.log('log rendering tests OK')
