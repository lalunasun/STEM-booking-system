<template>
  <div class="comments-page">
    <header class="page-header">
      <div>
        <h1>Student Comments</h1>
        <span>{{ data.total }} records</span>
      </div>
      <a-button v-if="canImport" type="primary" @click="openImport">
        <upload-outlined />
        Import Excel / CSV
      </a-button>
    </header>

    <div class="filter-bar">
      <a-input-search
        v-model:value="filters.keyword"
        allow-clear
        placeholder="Student or comment"
        style="width: 260px"
        @search="applyFilters"
        @pressEnter="applyFilters"
      />
      <a-select
        v-model:value="filters.course"
        allow-clear
        placeholder="All courses"
        style="width: 190px"
        :options="data.courses.map((course) => ({ label: course, value: course }))"
        @change="applyFilters"
      />
      <a-range-picker
        v-model:value="filters.dates"
        value-format="YYYY-MM-DD"
        @change="applyFilters"
      />
      <a-button @click="resetFilters">Reset</a-button>
    </div>

    <a-table
      row-key="id"
      size="middle"
      :loading="data.loading"
      :columns="columns"
      :data-source="data.rows"
      :scroll="{ x: 1040 }"
      :pagination="pagination"
      @change="handleTableChange"
    >
      <template #bodyCell="{ record, column }">
        <template v-if="column.key === 'date'">
          <span>{{ record.lesson_date || formatDate(record.created_time) }}</span>
        </template>
        <template v-else-if="column.key === 'student'">
          <button class="student-link" type="button" @click="openStudentProfile(record)">
            {{ record.student_name }}
          </button>
          <small v-if="record.parent_name">{{ record.parent_name }}</small>
        </template>
        <template v-else-if="column.key === 'course'">
          <span v-if="record.course">{{ record.course }}</span>
          <span v-else class="muted">Not matched</span>
        </template>
        <template v-else-if="column.key === 'content'">
          <button class="comment-preview" type="button" @click="openDetail(record)">
            {{ record.content }}
          </button>
        </template>
        <template v-else-if="column.key === 'teacher'">
          <span>{{ record.created_by }}</span>
          <small>{{ record.created_time }}</small>
        </template>
        <template v-else-if="column.key === 'action'">
          <a @click="openDetail(record)">View</a>
        </template>
      </template>
    </a-table>

    <a-drawer
      :visible="detail.visible"
      title="Comment detail"
      placement="right"
      width="min(560px, 100vw)"
      @close="detail.visible = false"
    >
      <dl class="comment-detail">
        <div>
          <dt>Student</dt>
          <dd>{{ detail.record.student_name || '-' }}</dd>
        </div>
        <div>
          <dt>Class date</dt>
          <dd>{{ detail.record.lesson_date || formatDate(detail.record.created_time) }}</dd>
        </div>
        <div>
          <dt>Course</dt>
          <dd>{{ detail.record.course || 'Not matched to a class' }}</dd>
        </div>
        <div v-if="detail.record.room">
          <dt>Room</dt>
          <dd>{{ detail.record.room }}</dd>
        </div>
        <div>
          <dt>Teacher</dt>
          <dd>{{ detail.record.created_by || '-' }}</dd>
        </div>
      </dl>
      <section class="full-comment">
        <h2>Learning record</h2>
        <p>{{ detail.record.content || '-' }}</p>
      </section>
    </a-drawer>

    <a-modal
      :visible="importModal.visible"
      title="Import comments from Excel"
      ok-text="Import"
      cancel-text="Cancel"
      :confirm-loading="importModal.loading"
      :ok-button-props="{ disabled: !importModal.file }"
      @ok="submitImport"
      @cancel="closeImport"
    >
      <a-alert
        type="info"
        show-icon
        message="Export the Google Drive sheet as Excel (.xlsx) or CSV, then upload it here."
        class="import-alert"
      />
      <a-upload-dragger
        accept=".xlsx,.xlsm,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
        :before-upload="beforeUpload"
        :file-list="importModal.fileList"
        :max-count="1"
        @remove="removeFile"
      >
        <p class="ant-upload-drag-icon"><inbox-outlined /></p>
        <p class="ant-upload-text">Select or drop an Excel / CSV file</p>
      </a-upload-dragger>
      <div class="column-guide">
        <strong>Recommended columns</strong>
        <code>Student name</code>
        <code>Class date</code>
        <code>Course</code>
        <code>Lesson progress</code>
        <code>Comment</code>
      </div>
      <a-alert
        v-if="importModal.result"
        :type="importModal.result.error_count ? 'warning' : 'success'"
        show-icon
        class="import-result"
        :message="`${importModal.result.created_count} imported, ${importModal.result.duplicate_count || 0} duplicates skipped, ${importModal.result.error_count} need review.`"
      />
      <div v-if="importModal.result?.errors?.length" class="import-errors">
        <div v-for="error in importModal.result.errors.slice(0, 8)" :key="`${error.row}-${error.error}`">
          Row {{ error.row }}: {{ error.error }}
        </div>
      </div>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { message } from 'ant-design-vue'
import { InboxOutlined, UploadOutlined } from '@ant-design/icons-vue'
import { commentListApi, importCommentsApi } from '/@/api/admin/student'
import { useUserStore } from '/@/store'

const userStore = useUserStore()
const router = useRouter()
const route = useRoute()
const canImport = computed(() => userStore.admin_user_role !== '2')

const columns = [
  { title: 'Class date', key: 'date', width: 120, fixed: 'left' },
  { title: 'Student', key: 'student', width: 180 },
  { title: 'Course', key: 'course', width: 150 },
  { title: 'Comment', key: 'content', minWidth: 380 },
  { title: 'Teacher / saved', key: 'teacher', width: 190 },
  { title: '', key: 'action', width: 72, fixed: 'right' },
]

const filters = reactive({
  keyword: '',
  course: undefined as string | undefined,
  dates: [] as string[],
})

const data = reactive({
  loading: false,
  rows: [] as any[],
  courses: [] as string[],
  total: 0,
  page: 1,
  pageSize: 20,
})

const detail = reactive({ visible: false, record: {} as any })
const importModal = reactive({
  visible: false,
  loading: false,
  file: null as any,
  fileList: [] as any[],
  result: null as any,
})

const pagination = computed(() => ({
  current: data.page,
  pageSize: data.pageSize,
  total: data.total,
  showSizeChanger: true,
  pageSizeOptions: ['20', '50', '100'],
  showTotal: (total: number) => `${total} comments`,
}))

const loadComments = async () => {
  data.loading = true
  try {
    const response = await commentListApi({
      keyword: filters.keyword,
      course: filters.course,
      date_from: filters.dates?.[0],
      date_to: filters.dates?.[1],
      page: data.page,
      page_size: data.pageSize,
    })
    data.rows = response.data.rows || []
    data.total = response.data.total || 0
    data.courses = response.data.courses || []
  } catch (error: any) {
    message.error(error?.msg || 'Comments could not be loaded')
  } finally {
    data.loading = false
  }
}

const applyFilters = () => {
  data.page = 1
  loadComments()
}

const resetFilters = () => {
  filters.keyword = ''
  filters.course = undefined
  filters.dates = []
  applyFilters()
}

const handleTableChange = (page: any) => {
  data.page = page.current
  data.pageSize = page.pageSize
  loadComments()
}

const formatDate = (value: string) => value ? value.slice(0, 10) : '-'

const openDetail = (record: any) => {
  detail.record = record
  detail.visible = true
}

const openStudentProfile = (record: any) => {
  router.push({
    name: 'student',
    query: { id: record.student_id, returnTo: route.fullPath },
  })
}

const openImport = () => {
  importModal.visible = true
  importModal.result = null
}

const closeImport = () => {
  importModal.visible = false
  importModal.file = null
  importModal.fileList = []
  importModal.result = null
}

const beforeUpload = (file: any) => {
  importModal.file = file
  importModal.fileList = [file]
  importModal.result = null
  return false
}

const removeFile = () => {
  importModal.file = null
  importModal.fileList = []
  return true
}

const submitImport = async () => {
  if (!importModal.file) return
  importModal.loading = true
  try {
    const formData = new FormData()
    formData.append('file', importModal.file)
    const response = await importCommentsApi(formData)
    importModal.result = response.data
    message.success(response.msg || 'Comments imported')
    data.page = 1
    await loadComments()
  } catch (error: any) {
    message.error(error?.msg || 'The comments could not be imported')
  } finally {
    importModal.loading = false
  }
}

onMounted(loadComments)
</script>

<style scoped lang="less">
.comments-page {
  min-width: 0;
  padding: 20px;
  background: #fff;
}

.page-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 18px;
}

.page-header h1 {
  margin: 0;
  color: #1f2937;
  font-size: 24px;
  line-height: 1.35;
}

.page-header span,
.muted,
.student-link + small,
.teacher-cell small {
  color: #7a8699;
}

.filter-bar {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  padding: 14px 0;
  border-top: 1px solid #edf0f4;
  border-bottom: 1px solid #edf0f4;
  margin-bottom: 16px;
}

.student-link,
.comment-preview {
  display: block;
  width: 100%;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  text-align: left;
  cursor: pointer;
}

.student-link {
  color: #1677ff;
  font-weight: 600;
}

.student-link + small,
td small {
  display: block;
  margin-top: 3px;
  color: #7a8699;
}

.comment-preview {
  display: -webkit-box;
  overflow: hidden;
  white-space: pre-line;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 3;
  line-height: 1.5;
}

.comment-detail {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 0;
  margin: 0;
  border-top: 1px solid #edf0f4;
}

.comment-detail > div {
  padding: 14px 0;
  border-bottom: 1px solid #edf0f4;
}

.comment-detail dt {
  color: #6b7280;
  font-size: 12px;
}

.comment-detail dd {
  margin: 4px 0 0;
  color: #1f2937;
  font-weight: 600;
}

.full-comment {
  padding-top: 24px;
}

.full-comment h2 {
  font-size: 16px;
}

.full-comment p {
  white-space: pre-wrap;
  color: #374151;
  line-height: 1.7;
}

.import-alert,
.import-result {
  margin-bottom: 16px;
}

.column-guide {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin: 16px 0;
}

.column-guide strong {
  width: 100%;
}

.column-guide code {
  padding: 3px 7px;
  border: 1px solid #d9e1ec;
  background: #f7f9fc;
  color: #3c4a5f;
}

.import-errors {
  max-height: 150px;
  overflow: auto;
  color: #ad6800;
  font-size: 13px;
}

@media (max-width: 720px) {
  .comments-page {
    padding: 14px;
  }

  .page-header {
    align-items: flex-start;
  }

  .filter-bar > * {
    width: 100% !important;
  }

  .comment-detail {
    grid-template-columns: 1fr;
  }
}
</style>
