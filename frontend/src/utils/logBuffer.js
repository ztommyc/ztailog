/**
 * 把后端按 recv(1024) 任意切块的日志数据重组成行，尽量还原 shell 终端的输出。
 *
 * 后端 _broadcast_log 每次发送一个原始字节块，块边界可能落在一行中间；
 * 老实现会把"未以换行结尾的缓冲"用 500ms 定时器强制成一行输出，
 * 随后到达的补齐换行又会切出一个空行 —— 页面上就表现为某两行之间
 * 突然拉开一大段空白。TTY 模式的 docker logs 用 \r\n 时更容易触发。
 */
export const createLineBuffer = (onLine, options = {}) => {
  const delay = options.delay ?? 500
  let pending = ''
  let timer = null
  let flushedPartial = false

  // 终端不会把行尾 CR 当文字显示
  const emit = (line) => onLine(line.replace(/\r+$/, ''))

  const cancelTimer = () => {
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
  }

  const flush = () => {
    cancelTimer()
    if (!pending) return false
    const line = pending
    pending = ''
    flushedPartial = true
    emit(line)
    return true
  }

  const push = (data) => {
    let full = pending + String(data == null ? '' : data)

    // 半行曾被定时器强制输出过；后续块开头补来的换行只是补齐这一行，
    // 吞掉它，避免多出一个空行。
    if (flushedPartial) full = full.replace(/^\r?\n/, '')
    flushedPartial = false

    const lines = full.split(/\r?\n/)
    pending = lines.pop() || ''

    // 缓冲以 \r 结尾说明 \r\n 被拆到两个块，先等下一块的 \n，不要提前 flush
    if (pending && !pending.endsWith('\r')) {
      cancelTimer()
      timer = setTimeout(() => {
        timer = null
        flush()
      }, delay)
    } else {
      cancelTimer()
    }
    return lines.map((line) => line.replace(/\r+$/, ''))
  }

  const reset = () => {
    cancelTimer()
    pending = ''
    flushedPartial = false
  }

  return { push, flush, reset }
}
