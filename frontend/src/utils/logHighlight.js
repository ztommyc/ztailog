import hljs from 'highlight.js'

// 终端会解析 ANSI 控制序列而不是把它们当文字显示，这里同样剥离：
// 标准 CSI（ESC [ 参数 中间 终止符）、OSC（ESC ] ... BEL/ST）以及单字符 ESC 序列。
const ANSI_PATTERN = /\x1b\[[0-?]*[ -/]*[@-~]|\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b[@-Z\\-_]/g

const HTML_MAP = {
  '&': '&amp;',
  '<': '&lt;',
  '>': '&gt;',
  '"': '&quot;',
  "'": '&#39;'
}

export const stripAnsi = (text) => String(text == null ? '' : text).replace(ANSI_PATTERN, '')

// 真正的 HTML 转义：日志内容可能来自不可信的远程主机，不能直接 v-html
export const escapeHtml = (text) => stripAnsi(text).replace(/[&<>"']/g, (m) => HTML_MAP[m])

export const escapeRegex = (str) => String(str).replace(/[.*+?^${}()|[\]\\]/g, '\\$&')

const KEYWORD_RULES = [
  { pattern: /\b(error|fail|failed|exception|fatal|critical|panic|err)\b/gi, cls: 'hljs-error-keyword' },
  { pattern: /\b(warning|warn|alert)\b/gi, cls: 'hljs-warning-keyword' },
  { pattern: /\b(success|done|completed|ok|succeeded|started)\b/gi, cls: 'hljs-success-keyword' },
  { pattern: /\b(info|information|notice)\b/gi, cls: 'hljs-info-keyword' }
]

// 只在高亮结果里的文本片段上做替换，绝不改动已生成的标签，避免破坏结构或引入注入点
const replaceInTextNodes = (html, transform) =>
  html.split(/(<[^>]*>)/g).map((seg) => seg.startsWith('<') ? seg : transform(seg)).join('')

// 只允许高亮用的 span / mark 标签，作为最后一道 XSS 兜底
const stripUnsafeTags = (html) =>
  html.replace(/<(?!\/?(?:span|mark)\b)[^>]*>/gi, '')

export const highlightLine = (line, options = {}) => {
  if (!line) return ''
  // highlight.js 的 .value 本身已经是转义过的安全 HTML。必须传原始文本：
  // 若先自行 escapeHtml，hljs 会再转义一次，v-html 就会把 &quot; &lt; &amp;
  // 等实体当成字面文本显示，与 shell 终端输出不一致。
  const raw = stripAnsi(line)
  let highlighted
  try {
    highlighted = hljs.highlightAuto(raw, ['accesslog', 'apache', 'nginx', 'json', 'shell']).value
  } catch (e) {
    highlighted = escapeHtml(raw)
  }
  // hljs 把单引号编码成 &#x27;，统一成 escapeHtml 使用的 &#39;，让关键词匹配对齐
  highlighted = highlighted.replace(/&#x27;/g, '&#39;')

  highlighted = replaceInTextNodes(highlighted, (text) =>
    KEYWORD_RULES.reduce(
      (acc, rule) => acc.replace(rule.pattern, (m) => `<span class="${rule.cls}">${m}</span>`),
      text
    )
  )

  const keyword = options.keyword
  if (keyword) {
    // 文本节点是 HTML 编码后的，关键词同样编码后才能命中 " < > & ' 等字符
    const regex = new RegExp(`(${escapeRegex(escapeHtml(keyword))})`, 'gi')
    highlighted = replaceInTextNodes(highlighted, (text) =>
      text.replace(regex, '<mark class="keyword-highlight">$1</mark>')
    )
  }
  return stripUnsafeTags(highlighted)
}
