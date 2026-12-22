// 日志重组回归测试：模拟后端 recv(1024) 任意切块，输出必须与 shell 终端行一致。
// push() 返回完整行（由组件 addLogLine），定时器 flush 的半行走 onLine 回调，两路都要收集。
const assert = require('node:assert')
const { createLineBuffer } = require(process.env.LOG_BUFFER_MODULE || '/tmp/logBuffer.cjs')

const delay = 20
const wait = (ms) => new Promise((r) => setTimeout(r, ms))

const makeBuffer = () => {
  const emitted = []
  const buffer = createLineBuffer((line) => emitted.push(line), { delay })
  const feed = (data) => {
    const lines = buffer.push(data)
    lines.forEach((l) => emitted.push(l))
    return lines
  }
  return { buffer, emitted, feed }
}

const main = async () => {
  // 1. 完整块
  {
    const { feed, emitted } = makeBuffer()
    assert.deepStrictEqual(feed('a\nb\nc\n'), ['a', 'b', 'c'])
    assert.deepStrictEqual(emitted, ['a', 'b', 'c'])
  }

  // 2. 半行被定时器输出后，后续块补来的换行不能凭空变成空行
  {
    const { feed, emitted } = makeBuffer()
    assert.deepStrictEqual(feed('a'), [])
    await wait(delay + 15)
    assert.deepStrictEqual(emitted, ['a'], '定时器应输出半行')
    assert.deepStrictEqual(feed('\nb\n'), ['b'], '补来的换行不能产生空行')
    assert.ok(!emitted.includes(''), '出现了多余空行')
    assert.deepStrictEqual(emitted, ['a', 'b'])
  }

  // 3. TTY 模式 \r\n 被切到两个块
  {
    const { feed, emitted } = makeBuffer()
    assert.deepStrictEqual(feed('a\r'), [])
    await wait(delay + 15)
    assert.deepStrictEqual(emitted, [], '缓冲以 \\r 结尾时不应提前 flush')
    assert.deepStrictEqual(feed('\nb\r\nc\r'), ['a', 'b'])
    assert.ok(!emitted.includes(''), '\\r\\n 跨块产生了空行')
    assert.deepStrictEqual(feed('\nd\n'), ['c', 'd'])
    assert.deepStrictEqual(emitted, ['a', 'b', 'c', 'd'])
  }

  // 4. 真实空行必须保留，行尾 CR 必须清掉
  {
    const { feed } = makeBuffer()
    const lines = feed('a\r\n\r\nb\r\n')
    assert.deepStrictEqual(lines, ['a', '', 'b'])
    assert.ok(lines.every((l) => !l.includes('\r')), '行尾残留 CR')
  }

  // 5. 整段 Go panic 堆栈按 1024 字节切块、块间延时超过定时器
  {
    const { buffer, feed, emitted } = makeBuffer()
    const terminal = [
      'github.com/kataras/iris/v12@12.2.1/core/router/router.go:343 +0x38',
      'net/http.serverHandler.ServeHTTP({0x4012358270}, {0x4ed6a838?}, 0x6?)',
      '    net/http/server.go:3142 +0xbc',
      '    net/http.(*conn).serve(0x40042aa120, {0x4ee47470, 0x4001db11a0})',
      '    net/http/server.go:2044 +0x508',
      'created by net/http.(*Server).Serve in goroutine 1',
      '    net/http/server.go:3290 +0x3f0'
    ]
    const data = terminal.join('\r\n') + '\r\n'
    for (let i = 0; i < data.length; i += 1024) {
      feed(data.slice(i, i + 1024))
      await wait(delay + 15)
    }
    buffer.flush()
    assert.deepStrictEqual(emitted, terminal,
      '重组后的行与终端不一致: ' + JSON.stringify(emitted))
  }

  // 6. flush / reset
  {
    const { buffer, feed, emitted } = makeBuffer()
    feed('tail')
    assert.strictEqual(buffer.flush(), true)
    assert.deepStrictEqual(emitted, ['tail'])
    feed('next')
    buffer.reset()
    assert.strictEqual(buffer.flush(), false)
    assert.deepStrictEqual(emitted, ['tail'])
  }

  console.log('log buffer tests OK')
}

main().catch((e) => { console.error(e); process.exit(1) })
