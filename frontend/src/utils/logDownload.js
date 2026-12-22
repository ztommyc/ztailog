// 下载逻辑从 LogViewer.vue 抽离，组件只负责传入上下文
const getLocalTimestamp = () => {
  const d = new Date()
  const pad = (n) => String(n).padStart(2, '0')
  return `${d.getFullYear()}${pad(d.getMonth() + 1)}${pad(d.getDate())}_${pad(d.getHours())}${pad(d.getMinutes())}${pad(d.getSeconds())}`
}

const safeFileName = (path) => String(path || '').replace(/\//g, '-').replace(/^-/, '')

export const downloadFullLog = async (ctx) => {
  const { ElMessage, ElLoading, downloadApi } = ctx
  if (ctx.currentLogType !== 'file') {
    ElMessage.warning('仅支持下载文件日志')
    return
  }
  if (!ctx.logPath) {
    ElMessage.warning('请输入日志路径')
    return
  }

  const loading = ElLoading.service({
    lock: true,
    text: '正在下载文件，请稍候...',
    background: 'rgba(0, 0, 0, 0.7)',
    spinner: 'el-icon-loading'
  })

  try {
    const response = await downloadApi.get(`/hosts/${ctx.host.id}/download`, {
      params: { file_path: ctx.logPath },
      timeout: 300000,
      onDownloadProgress: (e) => {
        if (e.total) {
          loading.setText(`正在下载文件: ${Math.round(e.loaded / e.total * 100)}%`)
        }
      }
    })
    loading.close()

    const contentType = response.headers['content-type'] || response.headers['Content-Type'] || ''
    const isZip = contentType.includes('application/zip')
    const timestamp = getLocalTimestamp()
    const filename = isZip
      ? `${ctx.host.host}_${safeFileName(ctx.logPath)}_${timestamp}.zip`
      : `${ctx.host.host}_full_${safeFileName(ctx.logPath)}_${timestamp}.log`

    const blob = new Blob([response.data], { type: contentType || 'text/plain' })
    const url = URL.createObjectURL(blob)
    const a = document.createElement('a')
    a.href = url
    a.download = filename
    document.body.appendChild(a)
    a.click()
    setTimeout(() => {
      document.body.removeChild(a)
      URL.revokeObjectURL(url)
    }, 100)

    const size = (blob.size / 1024 / 1024).toFixed(2)
    ElMessage.success(isZip ? `文件已压缩下载成功，压缩后大小: ${size} MB` : `文件下载成功，大小: ${size} MB`)
  } catch (error) {
    loading.close()
    let errorMsg = '下载失败'
    if (error.response) {
      if (error.response.data instanceof Blob) {
        const text = await error.response.data.text()
        try {
          errorMsg = JSON.parse(text).detail || errorMsg
        } catch {
          errorMsg = text || errorMsg
        }
      } else if (error.response.data?.detail) {
        errorMsg = error.response.data.detail
      }
    } else if (error.code === 'ECONNABORTED') {
      errorMsg = '下载超时，文件可能过大，请重试'
    } else if (error.message) {
      errorMsg = error.message
    }
    ElMessage.error(errorMsg)
  }
}

export const downloadCurrentLog = (ctx) => {
  const { ElMessage } = ctx
  const lines = ctx.logLines || []
  if (lines.length === 0) {
    ElMessage.warning('暂无日志内容')
    return
  }

  const timestamp = getLocalTimestamp()
  const hostName = ctx.host.host
  let filename
  switch (ctx.currentLogType) {
    case 'file':
      filename = `${hostName}_realtime_${safeFileName(ctx.logPath)}_${timestamp}.log`
      break
    case 'docker':
      filename = `${hostName}_realtime_docker_${ctx.selectedContainer || 'unknown'}_${timestamp}.log`
      break
    case 'podman':
      filename = `${hostName}_realtime_podman_${ctx.selectedContainer || 'unknown'}_${timestamp}.log`
      break
    case 'k8s':
      filename = `${hostName}_realtime_k8s_${ctx.selectedNamespace || 'default'}_${ctx.selectedPod || 'unknown'}_${timestamp}.log`
      break
    default:
      filename = `${hostName}_realtime_log_${timestamp}.log`
  }

  const header = `# Ztailog 日志导出
# 主机: ${ctx.host.name} (${ctx.host.host})
# 日志类型: ${ctx.getLogTypeName()}
# 导出时间: ${new Date().toLocaleString()}
# 日志行数: ${lines.length}
# ${'-'.repeat(60)}\n\n`
  const content = header + lines.map((line) => {
    if (typeof line === 'string') return line
    if (line && typeof line === 'object') return line.text || JSON.stringify(line)
    return String(line)
  }).join('\n')

  const blob = new Blob([content], { type: 'text/plain' })
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  document.body.removeChild(a)
  URL.revokeObjectURL(url)
  ElMessage.success(`当前日志下载成功，共 ${lines.length} 行`)
}
