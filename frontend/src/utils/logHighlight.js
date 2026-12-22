import hljs from 'highlight.js'

const ANSI_PATTERN = /(?:\x1b\[|\u001b\[|\\e\[)[0-9;]*[mGK]/g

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

export const highlightLine = (line, options = {}) => {
  if (!line) return ''
  const escaped = escapeHtml(line)
  let highlighted
  try {
    highlighted = hljs.highlightAuto(escaped, ['accesslog', 'apache', 'nginx', 'json', 'shell']).value
  } catch (e) {
    highlighted = escaped
  }

  highlighted = replaceInTextNodes(highlighted, (text) =>
    KEYWORD_RULES.reduce(
      (acc, rule) => acc.replace(rule.pattern, (m) => `<span class="${rule.cls}">${m}</span>`),
      text
    )
  )

  const keyword = options.keyword
  if (keyword) {
    const regex = new RegExp(`(${escapeRegex(keyword)})`, 'gi')
    highlighted = replaceInTextNodes(highlighted, (text) =>
      text.replace(regex, '<mark class="keyword-highlight">$1</mark>')
    )
  }
  return highlighted
}
