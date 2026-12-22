<template>
  <div class="log-viewer">
    <el-card class="log-card">
      <template #header>
        <div class="log-header">
          <div class="header-left">
            <el-icon :size="20"><Document /></el-icon>
            <span class="host-name">{{ host.name }}</span>
            <el-tag :type="logTypeTag" size="small">{{ getLogTypeName() }}</el-tag>
          </div>
          
          <div class="header-right">
            <el-select v-model="currentLogType" placeholder="选择日志类型" @change="handleTypeChange" size="default">
              <el-option label="文件日志" value="file" />
              <el-option label="Docker日志" value="docker" />
              <el-option label="Podman日志" value="podman" />
              <el-option label="K8s日志" value="k8s" />
            </el-select>
            
            <el-button-group style="margin-left: 12px">
              <el-button :icon="Refresh" @click="refreshLogs" :disabled="!isConnected" size="default">刷新</el-button>
              <!-- 下载按钮组 -->
              <el-dropdown @command="handleDownload" trigger="click">
                <el-button :icon="Download" size="default">
                  下载 <el-icon class="el-icon--right"><ArrowDown /></el-icon>
                </el-button>
				
                <template #dropdown>
                  <el-dropdown-menu>
                    <template v-if="currentLogType === 'file'">
                      <el-dropdown-item command="full">下载全量文件</el-dropdown-item>
                      <el-dropdown-item command="current">下载当前日志</el-dropdown-item>
                    </template>
                    <template v-else>
                      <el-dropdown-item command="current">下载当前日志</el-dropdown-item>
                    </template>
                  </el-dropdown-menu>
                </template>
			</el-dropdown>
              
              <el-button 
                :type="isConnected ? 'danger' : 'success'" 
                :icon="isConnected ? VideoPause : VideoPlay"
                @click="toggleLogging"
                size="default"
              >
                {{ isConnected ? '停止' : '开始' }}
              </el-button>
            </el-button-group>
          </div>
        </div>
      </template>
      
      <div class="log-controls" v-if="currentLogType">
        <el-form :inline="true">
          <el-form-item label="显示行数">
            <el-input-number 
              v-model="linesToShow" 
              :min="10" 
              :max="1000" 
              @change="updateLogConfig"
              size="default"
            />
          </el-form-item>
          
          <el-form-item label="自动滚动" style="margin-left: 12px">
            <el-switch v-model="autoScroll" />
          </el-form-item>
          
          <el-form-item label="语法高亮" style="margin-left: 12px">
            <el-switch v-model="enableHighlight" />
          </el-form-item>
		  
          <!-- 新增：关键词过滤 -->
          <el-form-item label="关键词过滤" style="margin-left: 12px">
            <el-input 
              v-model="filterKeyword"
              placeholder="输入关键词过滤日志"
              style="width: 200px"
              size="default"
              clearable
              @clear="clearFilter"
              @keyup.enter="applyFilter"
            >         
        <template #prefix>
          <el-icon><Search /></el-icon>
        </template>
        <template #append>
          <el-button @click="applyFilter" :type="filterActive ? 'primary' : 'default'">
            <el-icon><Filter /></el-icon>
          </el-button>
        </template>
      </el-input>
    </el-form-item>
    
    <!-- 过滤状态提示 -->
    <el-form-item v-if="filterActive" style="margin-left: 12px">
      <el-tag type="info" closable @close="clearFilter">
        过滤: {{ filterKeyword }} ({{ filteredCount }}/{{ originalLogLines.length }})
      </el-tag>
    </el-form-item>			
          <el-form-item v-if="currentLogType === 'file'" label="日志路径" class="log-path-input">
            <el-autocomplete
              v-model="logPath"
              :fetch-suggestions="querySearch"
              placeholder="/var/log/messages"
              style="width: 400px"
              size="default"
              clearable
              @select="handleSelectPath"
              @keyup.enter="handlePathEnter"
            >
                <template #default="{ item }">
                <div class="path-suggestion">
                  <div class="path-text">
                    <el-icon><Document /></el-icon>
                    <span>{{ item.value }}</span>
                  </div>
                  <div class="path-meta">
                    <span class="use-count">使用 {{ item.use_count }} 次</span>
                    <el-button 
                      type="danger" 
                      size="small" 
                      text 
                      @click.stop="deleteHistory(item.id)"
                      class="delete-btn"
                    >
                      删除
                    </el-button>
                  </div>
                </div>
              </template>
        </el-autocomplete>
            <el-button 
              v-if="logPathHistory.length > 0"
              type="danger" 
              text 
              size="small" 
              @click="clearAllHistory"
              style="margin-left: 8px"
            >
              清空历史
            </el-button>
          </el-form-item>
          
          <el-form-item v-if="currentLogType === 'docker'" label="选择容器">
            <el-select 
              v-model="selectedContainer" 
              placeholder="请选择容器"
              @change="handleContainerChange"
              style="width: 300px"
              size="default"
            >
              <el-option 
                v-for="container in dockerContainers" 
                :key="container.name"
                :label="container.name"
                :value="container.name"
              >
                <span>{{ container.name }}</span>
                <span style="float: right; color: #8492a6; font-size: 12px">
                  {{ container.status }}
                </span>
              </el-option>
            </el-select>
          </el-form-item>
          
          <el-form-item v-if="currentLogType === 'podman'" label="选择容器">
            <el-select 
              v-model="selectedContainer" 
              placeholder="请选择容器"
              @change="handleContainerChange"
              style="width: 300px"
              size="default"
            >
              <el-option 
                v-for="container in podmanContainers" 
                :key="container.name"
                :label="container.name"
                :value="container.name"
              >
                <span>{{ container.name }}</span>
                <span style="float: right; color: #8492a6; font-size: 12px">
                  {{ container.status }}
                </span>
              </el-option>
            </el-select>
          </el-form-item>
          
          <el-form-item v-if="currentLogType === 'k8s'" label="命名空间">
            <el-select 
              v-model="selectedNamespace" 
              placeholder="请选择命名空间"
              @change="loadK8sPods"
              style="width: 200px"
              size="default"
            >
              <el-option 
                v-for="ns in k8sNamespaces" 
                :key="ns"
                :label="ns"
                :value="ns"
              />
            </el-select>
          </el-form-item>
          
<el-form-item v-if="currentLogType === 'k8s'" label="Pod">
  <el-select 
    v-model="selectedPod" 
    placeholder="请选择Pod"
    @change="handleK8sChange"
    style="width: 400px"
    size="default"
  >
    <el-option 
      v-for="pod in k8sPods" 
      :key="pod.name"
      :label="pod.name"
      :value="pod.name"
    >
      <div class="k8s-pod-option">
        <span class="pod-name">{{ pod.name }}</span>
        <el-tag 
          :type="getPodStatusType(pod.status)" 
          size="small" 
          class="pod-status"
        >
          {{ pod.status }}
        </el-tag>
        <span class="pod-age">{{ pod.age }}</span>
      </div>
    </el-option>
  </el-select>
</el-form-item>
        </el-form>
      </div>
      <!-- 提示信息放在顶部，在滚动区域之前 -->
      <div class="log-loading-top">
        <div v-if="isConnected && logLines.length === 0" class="loading-msg">
          <el-icon class="is-loading"><Loading /></el-icon>
          正在获取日志...
        </div>
        <div v-if="!isConnected && logLines.length === 0" class="loading-msg">
          <el-icon><InfoFilled /></el-icon>
          点击"开始"按钮查看日志
        </div>
      </div>	  
      <!-- 原生滚动：虚拟滚动的动态高度在快滚时会因测量滞后出现行重叠，
           这里只渲染最近 RENDER_LIMIT 行并用 v-memo 缓存已渲染的行 -->
      <div ref="logContainer" class="log-scroller" @scroll.passive="onScroll">
        <div v-if="truncated" class="log-truncated-tip">
          仅显示最近 {{ RENDER_LIMIT }} 行，完整日志请使用"下载"
        </div>
        <div
          v-for="item in visibleLines"
          :key="item.id"
          class="log-line"
          v-memo="[item.html]"
          v-html="item.html"
        />
      </div>
    </el-card>
  </div>
</template>

<script setup>
import { ref, onMounted, onUnmounted, watch, nextTick, computed } from 'vue'
import { ElMessage, ElLoading, ElMessageBox } from 'element-plus'
import { Document, Refresh, Download, VideoPlay, VideoPause, ArrowDown,Search, Filter } from '@element-plus/icons-vue'
import api, { downloadApi } from '../stores/api'
import { escapeHtml, highlightLine } from '../utils/logHighlight'
import { downloadFullLog, downloadCurrentLog } from '../utils/logDownload'
import { createLineBuffer } from '../utils/logBuffer'
import 'highlight.js/styles/atom-one-dark.css'  // 使用 atom-one-dark 主题，适合深色背景


const props = defineProps({
  host: {
    type: Object,
    required: true
  },
  logConfig: {
    type: Object,
    default: () => ({})
  }
})

// 监听 host 变化，重置所有状态
watch(() => props.host, (newHost, oldHost) => {
  console.log('主机切换:', oldHost?.id, '->', newHost?.id)
  
  if (newHost && (!oldHost || newHost.id !== oldHost.id)) {
    resetAllState()
  }
}, { immediate: false })







const emit = defineEmits(['close'])

const currentLogType = ref('file')
const logPath = ref('')
const linesToShow = ref(100)
const autoScroll = ref(true)
const enableHighlight = ref(true)

const logLines = ref([])
let nextId = 0
const MAX_LOG_LINES = 50000
// 原生滚动下同时渲染的行数上限（类似终端 scrollback），避免 DOM 过多
const RENDER_LIMIT = 2000
const visibleLines = computed(() =>
  logLines.value.length > RENDER_LIMIT
    ? logLines.value.slice(-RENDER_LIMIT)
    : logLines.value
)
const truncated = computed(() => logLines.value.length > RENDER_LIMIT)

// 渲染结果缓存到行对象上，避免滚动/追加时反复跑 highlight.js
const renderLine = (text) => enableHighlight.value
  ? highlightLine(text, { keyword: filterActive.value ? filterKeyword.value : '' })
  : escapeHtml(text)

// 用户是否停在底部；离开底部时不再强制跟随，便于往上翻历史
const atBottom = ref(true)
const onScroll = () => {
  const el = logContainer.value
  if (!el) return
  atBottom.value = el.scrollHeight - el.scrollTop - el.clientHeight < 40
}

// 添加日志行的函数
const addLogLine = (text) => {
  const newLine = { id: nextId++, text: text, html: renderLine(text) }
  
  // 保存到原始日志
  originalLogLines.value.push(newLine)
  
  // 如果正在过滤，只添加匹配的日志
  if (filterActive.value && filterKeyword.value) {
    const keyword = filterKeyword.value.toLowerCase()
    if (text.toLowerCase().includes(keyword)) {
      logLines.value.push(newLine)
      filteredCount.value++
    }
  } else {
    logLines.value.push(newLine)
  }

  if (originalLogLines.value.length > MAX_LOG_LINES) {
    originalLogLines.value.splice(0, originalLogLines.value.length - MAX_LOG_LINES)
    const minId = originalLogLines.value[0].id
    if (logLines.value.length && logLines.value[0].id < minId) {
      logLines.value = logLines.value.filter(line => line.id >= minId)
    }
  }
}



// 其他变量
const logPathHistory = ref([])
const dockerContainers = ref([])
const podmanContainers = ref([])
const selectedContainer = ref('')
const k8sNamespaces = ref([])
const k8sPods = ref([])
const selectedNamespace = ref('default')
const selectedPod = ref('')

const filterKeyword = ref('')
const filterActive = ref(false)
const originalLogLines = ref([])  // 原始日志行
const filteredCount = ref(0)

// 高亮/过滤开关变化时重算可见行（一次性操作，滚动与追加时不再重算）
watch([enableHighlight, filterActive], () => {
  for (const line of visibleLines.value) {
    line.html = renderLine(line.text)
  }
})


// WebSocket相关
let ws = null
const isConnected = ref(false)


// 消息缓冲与分行已抽离到 utils/logBuffer.js（可按终端行为做回归测试）

const logPathInputRef = ref(null)

const logContainer = ref(null)



// 加载日志路径历史
const loadLogPathHistory = async () => {
  if (currentLogType.value === 'file') {
    try {
      const response = await api.get(`/hosts/${props.host.id}/log-history`)
      logPathHistory.value = response.data
    } catch (error) {
      console.error('加载历史路径失败:', error)
    }
  }
}

// 保存日志路径到历史
const saveLogPathHistory = async (path) => {
  if (!path || path.trim() === '') return
  
  try {
    await api.post(`/hosts/${props.host.id}/log-history`, null, {
      params: { log_path: path }
    })
    // 重新加载历史
    await loadLogPathHistory()
  } catch (error) {
    console.error('保存历史路径失败:', error)
  }
}

// 删除单条历史
const deleteHistory = async (historyId) => {
  try {
    await ElMessageBox.confirm('确定要删除这条历史记录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await api.post(`/hosts/${props.host.id}/log-history/${historyId}/delete`)
    await loadLogPathHistory()
    ElMessage.success('删除成功')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('删除失败')
    }
  }
}

// 清空所有历史
const clearAllHistory = async () => {
  try {
    await ElMessageBox.confirm('确定要清空所有历史记录吗？', '提示', {
      confirmButtonText: '确定',
      cancelButtonText: '取消',
      type: 'warning'
    })
    
    await api.post(`/hosts/${props.host.id}/log-history/clear`)
    await loadLogPathHistory()
    ElMessage.success('历史记录已清空')
  } catch (error) {
    if (error !== 'cancel') {
      ElMessage.error('清空失败')
    }
  }
}

// 搜索建议
const querySearch = (queryString, cb) => {
  const results = logPathHistory.value.map(item => ({
    value: item.log_path,
    id: item.id,
    use_count: item.use_count
  }))
  
  if (queryString) {
    const filtered = results.filter(item => 
      item.value.toLowerCase().includes(queryString.toLowerCase())
    )
    cb(filtered)
  } else {
    cb(results)
  }
}

// 选择历史路径
const handleSelectPath = (item) => {
  logPath.value = item.value
}

// 处理回车键
const handlePathEnter = () => {
  if (logPath.value && logPath.value.trim()) {
    saveLogPathHistory(logPath.value)
  }
}


const logTypeTag = computed(() => {
  const map = {
    file: 'info',
    docker: 'success',
    podman: 'warning',
    k8s: 'danger'
  }
  return map[currentLogType.value]
})

const getLogTypeName = () => {
  const map = {
    file: '文件日志',
    docker: 'Docker日志',
    podman: 'Podman日志',
    k8s: 'K8s日志'
  }
  return map[currentLogType.value]
}

// 转义与高亮已抽离到 utils/logHighlight.js（含真正的 HTML 转义）

// 把任意切块的数据重组成行：处理 \r\n 跨块、半行定时器补齐换行等问题
const lineBuffer = createLineBuffer((line) => {
  addLogLine(line)
  if (autoScroll.value) {
    scrollToBottom()
  }
}, { delay: 500 })

// 处理完整的日志行（消息缓冲和重组）
const processCompleteLines = (data) => {
  const lines = lineBuffer.push(data)
  lines.forEach(line => {
    const lastLine = logLines.value[logLines.value.length - 1]
    if (!lastLine || lastLine.text !== line) {
      addLogLine(line)
    }
  })

  if (autoScroll.value) {
    scrollToBottom()
  }
}

// 清空日志
const clearLogs = () => {
  logLines.value = []
  originalLogLines.value = []
  nextId = 0
  clearFilter()
}
// 滚动到底部函数（仅在用户停在底部时跟随，避免打断往上翻历史）
const scrollToBottom = () => {
  if (!autoScroll.value || !atBottom.value) return
  nextTick(() => {
    const el = logContainer.value
    if (el && atBottom.value) {
      el.scrollTop = el.scrollHeight
    }
  })
}


// 清空缓冲
const flushBuffer = () => {
  if (lineBuffer.flush()) {
    scrollToBottom()
  }
}

// 重置缓冲
const resetBuffer = () => {
  lineBuffer.reset()
}

// 下载逻辑已抽离到 utils/logDownload.js
const downloadContext = () => ({
  ElMessage, ElLoading, downloadApi,
  host: props.host,
  currentLogType: currentLogType.value,
  logPath: logPath.value,
  logLines: logLines.value,
  selectedContainer: selectedContainer.value,
  selectedNamespace: selectedNamespace.value,
  selectedPod: selectedPod.value,
  getLogTypeName
})

const handleDownload = async (command) => {
  const ctx = downloadContext()
  if (command === 'current') {
    downloadCurrentLog(ctx)
  } else if (command === 'full') {
    await downloadFullLog(ctx)
  }
}

const loadContainers = async () => {
  if (currentLogType.value === 'docker') {
    try {
      const response = await api.get(`/hosts/${props.host.id}/containers/docker`)
      dockerContainers.value = response.data
      if (dockerContainers.value.length > 0 && !selectedContainer.value) {
        selectedContainer.value = dockerContainers.value[0].name
      }
    } catch (error) {
      ElMessage.error('加载Docker容器失败')
    }
  } else if (currentLogType.value === 'podman') {
    try {
      const response = await api.get(`/hosts/${props.host.id}/containers/podman`)
      podmanContainers.value = response.data
      if (podmanContainers.value.length > 0 && !selectedContainer.value) {
        selectedContainer.value = podmanContainers.value[0].name
      }
    } catch (error) {
      ElMessage.error('加载Podman容器失败')
    }
  } else if (currentLogType.value === 'k8s') {
    try {
      const response = await api.get(`/hosts/${props.host.id}/containers/k8s`)
      k8sNamespaces.value = Object.keys(response.data)
      if (k8sNamespaces.value.length > 0) {
        selectedNamespace.value = k8sNamespaces.value[0]
        await loadK8sPods()
      }
    } catch (error) {
      ElMessage.error('加载K8s命名空间失败')
    }
  }
}

const loadK8sPods = async () => {
  try {
    const response = await api.get(`/hosts/${props.host.id}/containers/k8s`)
    const podsData = response.data[selectedNamespace.value] || []
    
    // 处理不同的数据格式
    if (Array.isArray(podsData)) {
      if (podsData.length > 0) {
        // 检查第一个元素是字符串还是对象
        if (typeof podsData[0] === 'string') {
          // 字符串数组，转换为对象格式
          k8sPods.value = podsData.map(name => ({
            name: name,
            status: 'Unknown',
            age: '-'
          }))
        } else {
          // 已经是对象数组
          k8sPods.value = podsData
        }
      } else {
        k8sPods.value = []
      }
    } else {
      k8sPods.value = []
    }
    
    // 自动选中第一个 Pod
    if (k8sPods.value.length > 0 && !selectedPod.value) {
      selectedPod.value = k8sPods.value[0].name
    }
  } catch (error) {
    console.error('加载K8s Pod失败:', error)
    ElMessage.error('加载K8s Pod失败')
    k8sPods.value = []
  }
}

// 修改 startLogging 中的清空逻辑
const startLogging = () => {
  if (ws) {
    ws.close()
  }
  
  resetBuffer()
  clearLogs()  // 清空日志
  
  const protocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const CONTEXT_PATH = '/ztailog'
  const wsUrl = `${protocol}//${window.location.host}${CONTEXT_PATH}/ws/logs/${props.host.id}`
  ws = new WebSocket(wsUrl)
  
  ws.onopen = () => {
    isConnected.value = true
    logLines.value = []
    resetBuffer()
    // 如果是文件日志，保存路径到历史
    if (currentLogType.value === 'file' && logPath.value) {
      saveLogPathHistory(logPath.value)
    }
    let message = {}
    if (currentLogType.value === 'file') {
      if (!logPath.value) {
        ElMessage.warning('请输入日志路径')
        ws.close()
        return
      }
      message = {
        type: 'file',
        path: logPath.value,
        lines: linesToShow.value
      }
    } else if (currentLogType.value === 'docker') {
      if (!selectedContainer.value) {
        ElMessage.warning('请选择容器')
        ws.close()
        return
      }
      message = {
        type: 'docker',
        container: selectedContainer.value,
        lines: linesToShow.value
      }
    } else if (currentLogType.value === 'podman') {
      if (!selectedContainer.value) {
        ElMessage.warning('请选择容器')
        ws.close()
        return
      }
      message = {
        type: 'podman',
        container: selectedContainer.value,
        lines: linesToShow.value
      }
    } else if (currentLogType.value === 'k8s') {
      if (!selectedNamespace.value || !selectedPod.value) {
        ElMessage.warning('请选择命名空间和Pod')
        ws.close()
        return
      }
      message = {
        type: 'k8s',
        namespace: selectedNamespace.value,
        pod: selectedPod.value,
        lines: linesToShow.value
      }
    }
    
    ws.send(JSON.stringify(message))
  }
  
  ws.onmessage = (event) => {
    let data
    try {
      data = JSON.parse(event.data)
    } catch (e) {
      console.error('解析消息失败:', e)
      return
    }
    
    if (data.type === 'log') {
      let logData = data.data
      if (typeof logData === 'string') {
        if (logData.charCodeAt(0) === 0xFEFF) {
          logData = logData.slice(1)
        }
        processCompleteLines(logData)
      }
    } else if (data.type === 'heartbeat') {
      // 心跳消息
    } else if (data.type === 'error') {
      console.error('服务器错误:', data.message)
      ElMessage.error(data.message)
      if (data.message.includes('不是文本文件')) {
        stopLogging()
      }
    } else if (data.type === 'warning') {
      console.warn('服务器警告:', data.message)
      ElMessage.warning(data.message)
    } else if (data.type === 'started') {
      console.log('开始跟踪:', data.message)
      ElMessage.success(data.message)
    } else if (data.type === 'stopped') {
      console.log('停止跟踪:', data.message)
      ElMessage.info(data.message)
    } else if (data.type === 'log_end') {
      // 日志流结束（容器已停止）
      console.log('日志流结束:', data.message)
      ElMessage.info(data.message)
      isConnected.value = false
    }
  }
  
  ws.onclose = () => {
    isConnected.value = false
    // 连接关闭时清空缓冲
    flushBuffer()
  }
  
  ws.onerror = (error) => {
    console.error('WebSocket错误:', error)
    ElMessage.error('WebSocket连接失败')
    isConnected.value = false
  }
}

const stopLogging = () => {
  if (ws && ws.readyState === WebSocket.OPEN) {
    ws.send(JSON.stringify({ type: 'stop' }))
    ws.close()
  }
  isConnected.value = false
  // 停止时清空缓冲
  flushBuffer()
}

const toggleLogging = () => {
  if (isConnected.value) {
    stopLogging()
  } else {
    startLogging()
  }
}

const refreshLogs = () => {
  if (isConnected.value) {
    stopLogging()
    setTimeout(() => {
      startLogging()
    }, 500)
  }
}

const updateLogConfig = async () => {
  try {
    await api.post(`/hosts/${props.host.id}/log-config/${currentLogType.value}`, {
      default_lines: linesToShow.value
    })
  } catch (error) {
    console.error('更新配置失败', error)
  }
  
  if (isConnected.value) {
    refreshLogs()
  }
}

const handleTypeChange = () => {
  console.log('日志类型切换:', currentLogType.value)	
  if (isConnected.value) {
    stopLogging()
  }
  clearLogs()
  resetBuffer()
  loadContainers()
  linesToShow.value = props.logConfig[currentLogType.value] || 100
  if (currentLogType.value === 'file') {
    loadLogPathHistory()
  }
  // 如果是 Docker/Podman，清空之前的容器选择
  if (currentLogType.value === 'docker' || currentLogType.value === 'podman') {
    selectedContainer.value = ''
  }
  
  // 如果是 K8s，重置命名空间和 Pod
  if (currentLogType.value === 'k8s') {
    selectedNamespace.value = 'default'
    selectedPod.value = ''
  }  
}


const handleContainerChange = () => {
  // 检查容器状态并提示
  let containerInfo = null
  if (currentLogType.value === 'docker') {
    containerInfo = dockerContainers.value.find(c => c.name === selectedContainer.value)
  } else if (currentLogType.value === 'podman') {
    containerInfo = podmanContainers.value.find(c => c.name === selectedContainer.value)
  }
  
  if (containerInfo) {
    const status = containerInfo.status.toLowerCase()
    if (status.includes('exited') || status.includes('stopped')) {
      ElMessage.info({
        message: `容器状态: ${containerInfo.status}，只能查看历史日志，无法实时跟踪`,
        duration: 3000
      })
    } else if (status.includes('running')) {
      ElMessage.success(`容器状态: ${containerInfo.status}，将实时跟踪日志`)
    }
  }
  
  if (isConnected.value) {
    refreshLogs()
  }
}

const handleK8sChange = () => {
  if (isConnected.value) {
    refreshLogs()
  }
}

// 重置所有状态的函数
const resetAllState = () => {
  console.log('重置所有状态')
  
  // 停止当前连接
  if (ws && ws.readyState === WebSocket.OPEN) {
    stopLogging()
  }
  
  // 重置日志类型
  currentLogType.value = 'file'
  
  // 重置文件日志相关
  logPath.value = ''
  
  // 重置容器相关
  selectedContainer.value = ''
  dockerContainers.value = []
  podmanContainers.value = []
  
  // 重置 K8s 相关
  selectedNamespace.value = 'default'
  selectedPod.value = ''
  k8sNamespaces.value = []
  k8sPods.value = []
  
  // 清空日志行（含原始缓存，避免跨主机串台）
  logLines.value = []
  originalLogLines.value = []
  nextId = 0
  filterActive.value = false
  filterKeyword.value = ''
  filteredCount.value = 0
  
  // 重置连接状态
  isConnected.value = false
  
  // 重置缓冲
  resetBuffer()
  
  // 加载新主机的配置
  if (currentLogType.value === 'file') {
    loadLogPathHistory()
  }
  loadContainers()
  linesToShow.value = props.logConfig[currentLogType.value] || 100
}


// 过滤函数
const applyFilter = () => {
  if (!filterKeyword.value || filterKeyword.value.trim() === '') {
    clearFilter()
    return
  }
  
  filterActive.value = true
  const keyword = filterKeyword.value.toLowerCase()
  
  // 过滤日志行
  const filtered = originalLogLines.value.filter(line => {
    const text = typeof line === 'string' ? line : line.text
    return text.toLowerCase().includes(keyword)
  })
  
  filteredCount.value = filtered.length
  
  // 更新显示
  if (logLines.value.length > 0 && typeof logLines.value[0] === 'object') {
    // 对象数组格式
    logLines.value = filtered
  } else {
    // 字符串数组格式
    logLines.value = filtered
  }
  
  if (filtered.length === 0) {
    ElMessage.info('没有找到包含关键词的日志')
  } else {
    ElMessage.success(`找到 ${filtered.length} 条匹配的日志`)
  }
}

// 清除过滤
const clearFilter = () => {
  filterActive.value = false
  filterKeyword.value = ''
  
  // 恢复原始日志
  if (originalLogLines.value.length > 0) {
    logLines.value = [...originalLogLines.value]
  }
  
  filteredCount.value = 0
  ElMessage.info('已清除过滤')
}



// 获取 Pod 状态对应的标签类型
const getPodStatusType = (status) => {
  const statusMap = {
    'Running': 'success',
    'Pending': 'warning',
    'Failed': 'danger',
    'Succeeded': 'info',
    'Unknown': 'info'
  }
  return statusMap[status] || 'info'
}


// 关键词高亮与正则转义已移到 utils/logHighlight.js

onMounted(() => {
  linesToShow.value = props.logConfig.file || 100
  loadContainers()
  if (currentLogType.value === 'file') {
    loadLogPathHistory()
  }
  watch(logLines, () => {
  if (autoScroll.value && isConnected.value) {
    scrollToBottom()
  }
}, { deep: false })
  
  
  
})

onUnmounted(() => {
  console.log('LogViewer 卸载，清理资源')	
  if (ws) {
    ws.close()
  }
  resetBuffer()

})



watch(currentLogType, handleTypeChange)
</script>

<style scoped>
.log-viewer {
  height: 100%;
  display: flex;
  flex-direction: column;
}

.log-card {
  height: 100%;
  display: flex;
  flex-direction: column;
  border-radius: 12px;
  box-shadow: 0 2px 12px rgba(0, 0, 0, 0.08);
  overflow: hidden;
}

.log-card :deep(.el-card__header) {
  background: #ffffff;
  border-bottom: 1px solid #e5e7eb;
  padding: 16px 20px;
}

.log-header {
  display: flex;
  justify-content: space-between;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.host-name {
  font-weight: bold;
  font-size: 16px;
  color: #1f2937;
}

.header-right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.log-controls {
  padding: 16px 20px;
  border-bottom: 1px solid #e5e7eb;
  background: #f9fafb;
}

.log-controls :deep(.el-form-item) {
  margin-bottom: 0;
  margin-right: 16px;
}

.log-scroller {
  flex: 1;
  min-height: 0;  /* 关键：允许 flex 子元素收缩 */
  height: 100%;
  background: #1e1e1e;
  overflow-y: auto;
  overflow-x: auto;
  /* 原生滚动：行按文档流排布，快滚不会出现虚拟滚动的测量错位/文字重叠 */
}

.log-truncated-tip {
  position: sticky;
  top: 0;
  z-index: 2;
  padding: 4px 12px;
  font-size: 12px;
  color: #e5c07b;
  background: #2d2d2d;
  border-bottom: 1px solid #444;
}

.log-line {
  padding: 4px 12px;
  border-bottom: 1px solid #2d2d2d;
  font-family: 'Courier New', 'Monaco', monospace;
  font-size: 12px;
  white-space: pre-wrap;      /* 改为 pre-wrap，允许自动换行 */
  word-wrap: break-word;      /* 长单词换行 */
  word-break: break-all;      /* 强制换行 */
  overflow-x: hidden;         /* 隐藏水平滚动条 */
  background: transparent;
  color: #abb2bf;
  line-height: 1.5;           /* 增加行高，让换行后更易读 */
  min-height: 28px;
  /* 确保盒模型正确 */
  box-sizing: border-box;
}


.log-line:hover {
  background: #2d2d2d;
}

/* 确保 highlight.js 样式覆盖正确 */
.log-line :deep(.hljs) {
  background: transparent;
  padding: 0;
  color: #abb2bf;
}
/* highlight.js 样式覆盖 - 适配深色背景 */
.log-line :deep(.hljs-keyword),
.log-line :deep(.hljs-literal),
.log-line :deep(.hljs-symbol),
.log-line :deep(.hljs-name) {
  color: #c678dd;
}

.log-line :deep(.hljs-string),
.log-line :deep(.hljs-doctag) {
  color: #98c379;
}

.log-line :deep(.hljs-number),
.log-line :deep(.hljs-regexp),
.log-line :deep(.hljs-link) {
  color: #d19a66;
}

.log-line :deep(.hljs-comment),
.log-line :deep(.hljs-quote) {
  color: #5c6370;
  font-style: italic;
}


.log-line :deep(.hljs-meta) {
  color: #e5c07b;
}

.log-line :deep(.hljs-title),
.log-line :deep(.hljs-section),
.log-line :deep(.hljs-selector-id) {
  color: #e5c07b;
}

.log-line :deep(.hljs-attr),
.log-line :deep(.hljs-variable),
.log-line :deep(.hljs-template-variable),
.log-line :deep(.hljs-type) {
  color: #e06c75;
}

.log-line :deep(.hljs-built_in),
.log-line :deep(.hljs-builtin-name) {
  color: #56b6c2;
}

.log-line :deep(.hljs-tag) {
  color: #e06c75;
}

/* 错误、警告等关键词自定义高亮 - 叠加在 highlight.js 之上 */
/* 自定义关键词高亮 */
.log-line :deep(.hljs-error-keyword) {
  color: #e06c75;
  font-weight: bold;
  background-color: rgba(224, 108, 117, 0.15);
  border-radius: 3px;
  padding: 0 2px;
}

.log-line :deep(.hljs-warning-keyword) {
  color: #e5c07b;
  font-weight: bold;
  background-color: rgba(229, 192, 123, 0.15);
  border-radius: 3px;
  padding: 0 2px;
}

.log-line :deep(.hljs-success-keyword) {
  color: #98c379;
  font-weight: bold;
  background-color: rgba(152, 195, 121, 0.15);
  border-radius: 3px;
  padding: 0 2px;
}

/* 响应式调整 */
@media (max-width: 768px) {
  .log-controls :deep(.el-form-item) {
    margin-bottom: 12px;
    width: 100%;
  }
  
  .log-controls :deep(.el-input),
  .log-controls :deep(.el-select) {
    width: 100% !important;
  }
  
  .header-right {
    width: 100%;
    justify-content: flex-start;
  }
}

/* 添加历史路径相关样式 */
.log-path-input {
  min-width: 450px;
}

.path-suggestion {
  display: flex;
  justify-content: space-between;
  align-items: center;
  width: 100%;
  padding: 4px 0;
}

.path-text {
  display: flex;
  align-items: center;
  gap: 8px;
  flex: 1;
  overflow: hidden;
}

.path-text .el-icon {
  flex-shrink: 0;
}

.path-text span {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
  font-family: monospace;
  font-size: 12px;
}

.path-meta {
  display: flex;
  align-items: center;
  gap: 12px;
  flex-shrink: 0;
}

.use-count {
  font-size: 11px;
  color: #909399;
}

.delete-btn {
  font-size: 12px;
  padding: 0 4px;
}

.delete-btn:hover {
  color: #f56c6c;
}

/* 自动完成下拉框样式 */
:deep(.el-autocomplete-suggestion) {
  max-height: 300px;
  overflow-y: auto;
}

:deep(.el-autocomplete-suggestion li) {
  padding: 8px 12px;
}

:deep(.el-autocomplete-suggestion li:hover) {
  background-color: #f5f7fa;
}
/* 顶部提示信息 */
.log-loading-top {
  background: #1e1e1e;
  border-bottom: 1px solid #2d2d2d;
  flex-shrink: 0;
}

.loading-msg {
  padding: 12px 20px;
  text-align: center;
  color: #9ca3af;
  font-style: italic;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 8px;
  font-size: 14px;
}

.loading-msg .el-icon {
  font-size: 16px;
}


/* 关键词高亮样式 */
.keyword-highlight {
  background-color: #ffeb3b;
  color: #000000;
  font-weight: bold;
  padding: 0 2px;
  border-radius: 3px;
}

/* 过滤输入框样式 */
.el-input-group__append .el-button {
  border-top-left-radius: 0;
  border-bottom-left-radius: 0;
}
/* 过滤状态标签 */
.el-tag {
  cursor: pointer;
}
/* K8s Pod 选项样式 */
.k8s-pod-option {
  display: flex;
  align-items: center;
  gap: 12px;
  width: 100%;
}

.pod-name {
  flex: 1;
  font-family: monospace;
  font-size: 13px;
}

.pod-status {
  flex-shrink: 0;
  font-size: 11px;
}

.pod-age {
  flex-shrink: 0;
  font-size: 11px;
  color: #909399;
}
</style>