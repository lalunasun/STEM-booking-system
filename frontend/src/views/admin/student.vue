<template>
  <div>
    <div v-if="!route.query.id" class="page-view">
      <div class="table-operations">
        <a-space>
          <a-button v-if="canManageStudents" type="primary" title="Create a student and enroll them in their first course" @click="openQuickAdd">Quick add + course</a-button>
          <a-button v-if="canManageStudents" @click="openTrialBooking">New trial student</a-button>
          <a-button v-if="canManageStudents" @click="openTrialReport">Trial report</a-button>
          <a-button v-if="canManageStudents" @click="openExpiryReport">Expiry report</a-button>
          <a-button v-if="canManageStudents" @click="openTeacherRenewalReport">Teacher report</a-button>
          <a-button v-if="canManageStudents" @click="openCreationLog">Add history</a-button>
          <a-button v-if="canManageStudents" @click="openImportComments">Import Comments</a-button>
          <a-button v-if="canManageStudents" danger @click="handleBatchDelete">Mass Delete</a-button>
          <a-input-search addon-before="Student" enter-button @search="onSearch" @change="onSearchChange" />
        </a-space>
      </div>

      <a-table
        size="middle"
        rowKey="id"
        :loading="data.loading"
        :columns="columns"
        :data-source="data.studentList"
        :scroll="{ x: 1200 }"
        :row-selection="canManageStudents ? rowSelection : null"
        :pagination="{
          size: 'default',
          current: data.page,
          pageSize: data.pageSize,
          onChange: (current) => (data.page = current),
          showSizeChanger: false,
          showTotal: (total) => `Total of ${total} data`,
        }"
      >
        <template #bodyCell="{ text, record, column }">
          <template v-if="column.key === 'parent'">
            <div class="parent-identity">
              <strong>{{ record.parent_name || record.parent_username || '-' }}</strong>
              <span v-if="record.parent_username">@{{ record.parent_username }}</span>
              <span v-if="record.parent">User ID {{ record.parent }}</span>
            </div>
          </template>
          <template v-if="column.key === 'active_classes'">
            <div class="class-list">
              <div v-for="item in record.active_classes" :key="item">{{ item }}</div>
              <span v-if="!record.active_classes || record.active_classes.length === 0">-</span>
            </div>
          </template>
          <template v-if="column.key === 'active_terms'">
            <span>{{ formatList(record.active_terms) }}</span>
          </template>
          <template v-if="column.key === 'absences'">
            <a-badge
              :count="record.absence_records?.length || 0"
              :show-zero="true"
              :number-style="{
                backgroundColor: record.absence_records?.length ? '#fff1f0' : '#f5f5f5',
                color: record.absence_records?.length ? '#cf1322' : '#8c8c8c',
                boxShadow: 'none',
              }"
            />
          </template>
          <template v-if="column.key === 'operation'">
            <span>
              <a @click="handleView(record)">View Detail</a>
              <template v-if="canManageStudents">
                <a-divider type="vertical" />
                <a @click="handleEdit(record)">Edit</a>
                <a-divider type="vertical" />
                <a-popconfirm title="Sure to delete?" ok-text="Yes" cancel-text="No" @confirm="confirmDelete(record)">
                <a href="#" style="color: red;">Delete</a>
                </a-popconfirm>
              </template>
            </span>
          </template>
        </template>
      </a-table>
    </div>

    <a-modal
      v-model:visible="trialReport.visible"
      title="Trial conversion report"
      width="1120px"
      :footer="null"
    >
      <a-spin :spinning="trialReport.loading">
        <div class="trial-report-summary">
          <div><span>Trial students</span><strong>{{ trialReport.summary.total_students || 0 }}</strong></div>
          <div><span>Converted</span><strong>{{ trialReport.summary.converted || 0 }}</strong></div>
          <div><span>Not converted</span><strong>{{ trialReport.summary.not_converted || 0 }}</strong></div>
          <div><span>Follow-up</span><strong>{{ trialReport.summary.follow_up || 0 }}</strong></div>
          <div><span>Pending</span><strong>{{ trialReport.summary.pending || 0 }}</strong></div>
          <div class="trial-rate"><span>Conversion rate</span><strong>{{ formatConversionRate(trialReport.summary.conversion_rate) }}</strong></div>
        </div>
        <div class="trial-rate-note">Converted ÷ (Converted + Not converted). Pending and Follow-up are excluded.</div>
        <a-table
          size="small"
          row-key="package_key"
          :columns="trialReportColumns"
          :data-source="trialReport.rows"
          :pagination="{ pageSize: 10, showSizeChanger: false }"
          :scroll="{ x: 1040 }"
        >
          <template #bodyCell="{ record, column }">
            <template v-if="column.key === 'student'">
              <a @click="openTrialReportStudent(record)">{{ record.student_name }}</a>
            </template>
            <template v-if="column.key === 'sessions'">
              <div v-for="session in record.sessions" :key="session.session_id" class="trial-report-session">
                <span>{{ session.date }} · {{ session.course }} · {{ session.time }}</span>
                <a-tag :color="session.teacher_name ? 'blue' : 'orange'">
                  {{ session.teacher_name || 'Teacher not assigned' }}
                </a-tag>
              </div>
            </template>
            <template v-if="column.key === 'outcome'">
              <a-tag v-if="record.status === 'canceled'">Canceled</a-tag>
              <a-tag v-else :color="trialOutcomeColor(record.outcome_status)">{{ trialOutcomeLabel(record.outcome_status) }}</a-tag>
            </template>
          </template>
        </a-table>
      </a-spin>
    </a-modal>

    <a-modal
      v-model:visible="expiryReport.visible"
      title="Enrollment expiry report"
      width="1180px"
      :footer="null"
    >
      <a-spin :spinning="expiryReport.loading">
        <div class="expiry-report-toolbar">
          <div>
            <span>Expiring within</span>
            <a-select v-model:value="expiryReport.days" style="width: 150px" @change="loadExpiryReport">
              <a-select-option :value="30">Next 30 days</a-select-option>
              <a-select-option :value="60">Next 60 days</a-select-option>
              <a-select-option :value="90">Next 90 days</a-select-option>
            </a-select>
          </div>
          <div>
            <span>Term</span>
            <a-select v-model:value="expiryReport.termId" allow-clear placeholder="All active terms" style="width: 220px">
              <a-select-option v-for="term in expiryReport.terms" :key="term.term_id" :value="term.term_id">
                {{ term.term_title }}
              </a-select-option>
            </a-select>
          </div>
          <span class="expiry-report-date">As of {{ expiryReport.asOfDate || '-' }}</span>
        </div>

        <div class="expiry-report-summary">
          <div><span>Active terms</span><strong>{{ expiryReport.summary.active_terms || 0 }}</strong></div>
          <div><span>Expiring students</span><strong>{{ expiryReport.summary.expiring_students || 0 }}</strong></div>
          <div><span>Expiring enrollments</span><strong>{{ expiryReport.summary.expiring_enrollments || 0 }}</strong></div>
          <div><span>Nearest expiry</span><strong class="expiry-report-nearest">{{ expiryReport.summary.nearest_expiry_date || '-' }}</strong></div>
        </div>

        <h3 class="expiry-report-heading">Term overview</h3>
        <a-table
          size="small"
          row-key="term_id"
          :columns="expiryTermColumns"
          :data-source="expiryReport.terms"
          :pagination="false"
          :scroll="{ x: 930 }"
        />

        <h3 class="expiry-report-heading">Students and courses</h3>
        <a-table
          size="small"
          row-key="order_id"
          :columns="expiryStudentColumns"
          :data-source="filteredExpiryRows"
          :pagination="{ pageSize: 10, showSizeChanger: false }"
          :scroll="{ x: 1000 }"
        >
          <template #bodyCell="{ record, column }">
            <template v-if="column.key === 'student'">
              <a @click="openExpiryReportStudent(record)">{{ record.student_name }}</a>
              <div v-if="record.parent_account" class="expiry-parent-account">@{{ record.parent_account }}</div>
            </template>
            <template v-if="column.key === 'schedule'">
              {{ [record.day, record.time, record.room].filter(Boolean).join(' · ') || '-' }}
            </template>
            <template v-if="column.key === 'days_remaining'">
              <a-tag :color="expiryDaysColor(record.days_remaining)">{{ record.days_remaining }} days</a-tag>
            </template>
          </template>
        </a-table>
      </a-spin>
    </a-modal>

    <a-modal
      v-model:visible="teacherRenewalReport.visible"
      title="Teacher enrollment report"
      width="1320px"
      :footer="null"
    >
      <a-spin :spinning="teacherRenewalReport.loading">
        <div class="expiry-report-toolbar">
          <div>
            <span>Term</span>
            <a-select v-model:value="teacherRenewalReport.termId" style="width: 230px" @change="loadTeacherRenewalReport">
              <a-select-option v-for="term in teacherRenewalReport.terms" :key="term.term_id" :value="term.term_id">
                {{ term.term_title }} · {{ term.enrollments }} enrollments
              </a-select-option>
            </a-select>
          </div>
          <div>
            <span>Expiry window</span>
            <a-select v-model:value="teacherRenewalReport.days" style="width: 170px" @change="loadTeacherRenewalReport">
              <a-select-option :value="30">Past / next 30 days</a-select-option>
              <a-select-option :value="60">Past / next 60 days</a-select-option>
              <a-select-option :value="90">Past / next 90 days</a-select-option>
              <a-select-option :value="180">Past / next 180 days</a-select-option>
              <a-select-option :value="365">Past / next 365 days</a-select-option>
            </a-select>
          </div>
          <span class="expiry-report-date">As of {{ teacherRenewalReport.asOfDate || '-' }}</span>
        </div>

        <a-alert
          class="teacher-report-note"
          type="info"
          show-icon
          message="Current teacher allocation"
          description="Students are assigned from their current regular class room and weekday. Temporary reschedules do not change teacher ownership. A renewal is counted only after a later formal enrollment is saved in the system."
        />

        <div class="teacher-renewal-summary">
          <div><span>Teachers</span><strong>{{ teacherRenewalReport.summary.teachers || 0 }}</strong></div>
          <div><span>Class rows</span><strong>{{ teacherRenewalReport.summary.class_rows || 0 }}</strong></div>
          <div><span>Enrollments</span><strong>{{ teacherRenewalReport.summary.enrollments || 0 }}</strong></div>
          <div><span>Distinct students</span><strong>{{ teacherRenewalReport.summary.distinct_students || 0 }}</strong></div>
          <div><span>Expiring students</span><strong>{{ teacherRenewalReport.summary.expiring_students || 0 }}</strong></div>
          <div><span>Planned renewal</span><strong class="planned-number">{{ teacherRenewalReport.summary.planned_students || 0 }}</strong></div>
          <div><span>Renewed</span><strong class="renewed-number">{{ teacherRenewalReport.summary.renewed_students || 0 }}</strong></div>
          <div><span>Needs follow-up</span><strong class="follow-up-number">{{ teacherRenewalReport.summary.needs_follow_up_students || 0 }}</strong></div>
        </div>

        <h3 class="expiry-report-heading">Teacher overview</h3>
        <a-table
          size="small"
          row-key="teacher_name"
          :columns="teacherRenewalSummaryColumns"
          :data-source="teacherRenewalReport.teachers"
          :pagination="false"
          :scroll="{ x: 1080 }"
        />

        <div class="teacher-renewal-detail-heading">
          <h3 class="expiry-report-heading">Expiring students and renewal status</h3>
          <a-space>
            <a-select v-model:value="teacherRenewalReport.teacherFilter" allow-clear placeholder="All teachers" style="width: 170px">
              <a-select-option v-for="teacher in teacherRenewalReport.teachers" :key="teacher.teacher_name" :value="teacher.teacher_name">
                {{ teacher.teacher_name }}
              </a-select-option>
            </a-select>
            <a-select v-model:value="teacherRenewalReport.statusFilter" allow-clear placeholder="All statuses" style="width: 180px">
              <a-select-option value="renewed_same_course">Renewed · same course</a-select-option>
              <a-select-option value="renewed_other_course">Renewed · other course</a-select-option>
              <a-select-option value="pending">Pending expiry</a-select-option>
              <a-select-option value="not_renewed">Expired · not renewed</a-select-option>
            </a-select>
          </a-space>
        </div>
        <a-table
          size="small"
          row-key="order_id"
          :columns="teacherRenewalDetailColumns"
          :data-source="filteredTeacherRenewalRows"
          :pagination="{ pageSize: 10, showSizeChanger: false }"
          :scroll="{ x: 1550 }"
        >
          <template #bodyCell="{ record, column }">
            <template v-if="column.key === 'student'">
              <a @click="openTeacherRenewalStudent(record)">{{ record.student_name }}</a>
              <div v-if="record.parent_account" class="expiry-parent-account">@{{ record.parent_account }}</div>
            </template>
            <template v-if="column.key === 'schedule'">
              {{ [record.day, record.time, record.room].filter(Boolean).join(' · ') || '-' }}
            </template>
            <template v-if="column.key === 'renewal_status'">
              <a-tag :color="renewalStatusColor(record.renewal_status)">{{ renewalStatusLabel(record.renewal_status) }}</a-tag>
            </template>
            <template v-if="column.key === 'renewal_plan'">
              <template v-if="record.renewal_plan">
                <a-tag :color="renewalPlanColor(record.renewal_plan.status)">
                  {{ renewalPlanLabel(record.renewal_plan.status) }}
                </a-tag>
                <div class="renewal-plan-detail">
                  {{ [record.renewal_plan.planned_course, record.renewal_plan.planned_teacher, record.renewal_plan.planned_term].filter(Boolean).join(' · ') }}
                </div>
              </template>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'renewal'">
              <span v-if="record.renewal_term">
                {{ [record.renewal_term, record.renewal_course, record.renewal_start_date].filter(Boolean).join(' · ') }}
              </span>
              <span v-else>-</span>
            </template>
            <template v-if="column.key === 'operation'">
              <span v-if="['renewed_same_course', 'renewed_other_course'].includes(record.renewal_status)">Completed</span>
              <a v-else @click="openRenewalPlan(record)">{{ record.renewal_plan ? 'Edit plan' : 'Set plan' }}</a>
            </template>
          </template>
        </a-table>
      </a-spin>
    </a-modal>

    <a-modal
      v-model:visible="renewalPlanEditor.visible"
      :title="`Renewal plan · ${renewalPlanEditor.studentName}`"
      ok-text="Save plan"
      cancel-text="Cancel"
      :confirm-loading="renewalPlanEditor.saving"
      @ok="saveRenewalPlan"
      @cancel="closeRenewalPlan"
    >
      <a-form :label-col="{ style: { width: '135px' } }">
        <a-form-item label="Current enrollment">
          <strong>{{ renewalPlanEditor.currentCourse }}</strong>
          <div>{{ renewalPlanEditor.currentTeacher || 'Unassigned' }}</div>
        </a-form-item>
        <a-form-item label="Plan" required>
          <a-select v-model:value="renewalPlanEditor.status">
            <a-select-option value="same_course_same_teacher">Renew same course · same teacher</a-select-option>
            <a-select-option value="upgrade_same_teacher">Upgrade course · same teacher</a-select-option>
            <a-select-option value="renew_different">Different class or teacher</a-select-option>
            <a-select-option value="follow_up">Follow up later</a-select-option>
            <a-select-option value="not_renewing">Not renewing</a-select-option>
          </a-select>
        </a-form-item>
        <template v-if="renewalPlanNeedsDestination">
          <a-form-item label="Planned term">
            <a-select v-model:value="renewalPlanEditor.plannedTermId" allow-clear placeholder="Optional">
              <a-select-option v-for="term in renewalPlanEditor.terms" :key="term.id" :value="term.id">
                {{ term.title }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="Planned course" :required="renewalPlanEditor.status === 'upgrade_same_teacher'">
            <a-auto-complete
              v-model:value="renewalPlanEditor.plannedCourse"
              :options="renewalPlanEditor.courses"
              placeholder="Course after renewal"
              allow-clear
            />
          </a-form-item>
          <a-form-item label="Planned teacher">
            <a-auto-complete
              v-model:value="renewalPlanEditor.plannedTeacher"
              :options="renewalPlanEditor.teachers"
              placeholder="Leave blank if not decided"
              allow-clear
            />
          </a-form-item>
        </template>
        <a-form-item v-if="renewalPlanEditor.status === 'follow_up'" label="Follow-up date">
          <a-date-picker v-model:value="renewalPlanEditor.followUpDate" value-format="YYYY-MM-DD" style="width: 100%" />
        </a-form-item>
        <a-form-item label="Note">
          <a-textarea v-model:value="renewalPlanEditor.note" :rows="3" :maxlength="500" show-count placeholder="Optional" />
        </a-form-item>
        <a-form-item v-if="renewalPlanEditor.hasExistingPlan" label=" ">
          <a-popconfirm title="Clear this renewal plan?" ok-text="Clear" cancel-text="Cancel" @confirm="clearRenewalPlan">
            <a-button danger>Clear plan</a-button>
          </a-popconfirm>
        </a-form-item>
      </a-form>
    </a-modal>

    <a-modal
      :visible="modal.visible"
      :forceRender="true"
      :title="modal.title"
      ok-text="OK"
      cancel-text="Cancel"
      @cancel="handleCancel"
      @ok="handleOk"
    >
      <a-form ref="myform" :label-col="{ style: { width: '110px' } }" :model="modal.form" :rules="modal.rules">
        <a-row :gutter="24">
          <a-col span="24">
            <a-form-item label="Student name" name="name">
              <a-input placeholder="Please enter" v-model:value="modal.form.name" allowClear />
            </a-form-item>
          </a-col>
          <a-col span="24">
            <a-form-item label="Age" name="age">
              <a-input-number placeholder="Please enter" v-model:value="modal.form.age" :min="1" :max="99" style="width: 100%" />
            </a-form-item>
          </a-col>
          <a-col span="24">
            <a-form-item label="Gender" name="gender">
              <a-select
                placeholder="Optional"
                allowClear
                v-model:value="modal.form.gender"
                :options="[
                  { value: 'M', label: 'Male' },
                  { value: 'F', label: 'Female' },
                  { value: 'Other', label: 'Other' },
                ]"
              />
            </a-form-item>
          </a-col>
          <a-col span="24">
            <a-form-item label="Parent" name="parent" extra="Optional. You can link a parent account later.">
              <a-select
                placeholder="Optional"
                allowClear
                show-search
                optionFilterProp="label"
                v-model:value="modal.form.parent"
                :options="modal.parentData"
              />
            </a-form-item>
          </a-col>
          <a-col span="24">
            <a-form-item label="Remark" name="remark">
              <a-textarea
                v-model:value="modal.form.remark"
                placeholder="Optional internal note"
                :rows="3"
                :maxlength="500"
                show-count
              />
            </a-form-item>
          </a-col>
        </a-row>
      </a-form>
    </a-modal>

    <a-drawer
      :visible="quick.visible"
      title="Quick Add Student"
      placement="right"
      width="min(560px, 100vw)"
      @close="closeQuickAdd"
    >
      <a-form :label-col="{ style: { width: '120px' } }">
        <a-divider orientation="left">Student information</a-divider>
        <a-form-item label="Student name" required>
          <a-input v-model:value="quick.form.name" placeholder="Required" allowClear />
        </a-form-item>
        <a-form-item label="Age">
          <a-input-number v-model:value="quick.form.age" :min="1" :max="99" style="width: 100%" />
        </a-form-item>
        <a-form-item label="Gender">
          <a-select
            v-model:value="quick.form.gender"
            placeholder="Optional"
            allow-clear
            :options="[
              { value: 'M', label: 'Male' },
              { value: 'F', label: 'Female' },
              { value: 'Other', label: 'Other' },
            ]"
          />
        </a-form-item>
        <a-form-item label="Parent" extra="Optional. You can link a parent account later.">
          <a-select
            v-model:value="quick.form.parent"
            placeholder="Optional"
            allow-clear
            show-search
            optionFilterProp="label"
            :options="quick.parentData"
          />
        </a-form-item>
        <a-form-item label="Note">
          <a-textarea v-model:value="quick.form.remark" :rows="2" :maxlength="500" show-count />
        </a-form-item>

        <a-divider orientation="left">First class</a-divider>
        <a-form-item label="Term" required>
          <a-select
            v-model:value="quick.form.term"
            placeholder="Select term"
            show-search
            optionFilterProp="label"
            allow-clear
            @change="handleQuickTermChange"
          >
            <a-select-option
              v-for="term in quick.terms"
              :key="term.id"
              :value="term.id"
              :label="term.title"
            >
              {{ term.title }}
            </a-select-option>
          </a-select>
        </a-form-item>
        <div class="quick-filter-grid">
          <a-form-item label="Start date" required>
            <a-date-picker
              v-model:value="quick.form.startDate"
              value-format="YYYY-MM-DD"
              :disabled-date="disableQuickStartDate"
              style="width: 100%"
              @change="clearQuickResults"
            />
          </a-form-item>
          <a-form-item label="End date" required>
            <a-date-picker
              v-model:value="quick.form.endDate"
              value-format="YYYY-MM-DD"
              :disabled-date="disableQuickEndDate"
              style="width: 100%"
              @change="clearQuickResults"
            />
          </a-form-item>
        </div>
        <a-form-item label="Course" required>
          <a-select
            v-model:value="quick.form.course"
            placeholder="Select course"
            show-search
            optionFilterProp="label"
            allow-clear
            @change="handleQuickCourseChange"
          >
            <a-select-option
              v-for="course in quickCourseOptions"
              :key="course"
              :value="course"
              :label="course"
            >
              {{ course }}
            </a-select-option>
          </a-select>
        </a-form-item>
        <div class="quick-filter-grid">
          <a-form-item label="Day">
            <a-select v-model:value="quick.form.day" placeholder="Any day" allow-clear @change="clearQuickResults">
              <a-select-option v-for="day in quickDayOptions" :key="day" :value="day">
                {{ dayLabel(day) }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="Time">
            <a-select v-model:value="quick.form.time" placeholder="Any time" allow-clear @change="clearQuickResults">
              <a-select-option v-for="time in quickTimeOptions" :key="time.id" :value="time.id">
                {{ time.label }}
              </a-select-option>
            </a-select>
          </a-form-item>
        </div>
        <a-button block :loading="quick.searching" @click="findAvailableSlots">Find Available Slots</a-button>

        <div v-if="quick.searched" ref="quickResultsSection" class="quick-search-results" aria-live="polite">
          <div v-if="quick.results.length" class="quick-results">
            <div class="quick-results-title">
              {{ quick.results.length }} available room/time {{ quick.results.length === 1 ? 'option' : 'options' }}
            </div>
            <button
              v-for="slot in quick.results"
              :key="slot.slot_key"
              type="button"
              class="quick-slot"
              :class="{ selected: quick.selectedSlot?.slot_key === slot.slot_key, full: !isQuickSlotAvailable(slot) }"
              :disabled="!isQuickSlotAvailable(slot)"
              @click="selectQuickSlot(slot)"
            >
              <span class="quick-slot-main">
                <strong>{{ slot.title }}</strong>
                <small v-if="slot.new_class">New class</small>
                <span>{{ dayLabel(slot.day) }} {{ slot.time || '-' }} · {{ slot.room || 'Room TBD' }}</span>
              </span>
              <span class="quick-slot-capacity">
                {{ slot.enrolled_count }}/{{ slot.capacity ?? '-' }}
                <small v-if="slot.available_seats !== null && slot.available_seats !== undefined">
                  {{ isQuickSlotAvailable(slot) ? `${slot.available_seats} left` : 'Full' }}
                </small>
              </span>
            </button>
          </div>
          <a-empty v-else description="No matching class found" />
        </div>
      </a-form>

      <template #footer>
        <div class="quick-drawer-footer">
          <a-button @click="closeQuickAdd">Cancel</a-button>
          <a-button type="primary" :loading="quick.saving" :disabled="!quick.selectedSlot" @click="saveQuickStudent">
            Save Student & Class
          </a-button>
        </div>
      </template>
    </a-drawer>

    <a-drawer
      :visible="courseAdd.visible"
      :title="`Add course · ${courseAdd.studentName}`"
      placement="right"
      width="min(620px, 100vw)"
      @close="closeCourseAdd"
    >
      <a-alert
        type="info"
        show-icon
        message="This adds a new active course to the existing student. It does not replace their current courses."
        class="course-add-notice"
      />
      <a-form :label-col="{ style: { width: '120px' } }">
        <a-form-item label="Term" required>
          <a-select
            v-model:value="courseAdd.form.term"
            placeholder="Select term"
            show-search
            optionFilterProp="label"
            @change="handleCourseAddTermChange"
          >
            <a-select-option
              v-for="term in quick.terms"
              :key="term.id"
              :value="term.id"
              :label="term.title"
            >
              {{ term.title }}
            </a-select-option>
          </a-select>
        </a-form-item>
        <div class="quick-filter-grid">
          <a-form-item label="Start date" required>
            <a-date-picker
              v-model:value="courseAdd.form.startDate"
              value-format="YYYY-MM-DD"
              :disabled-date="disableCourseAddStartDate"
              style="width: 100%"
              @change="clearCourseAddResults"
            />
          </a-form-item>
          <a-form-item label="End date" required>
            <a-date-picker
              v-model:value="courseAdd.form.endDate"
              value-format="YYYY-MM-DD"
              :disabled-date="disableCourseAddEndDate"
              style="width: 100%"
              @change="clearCourseAddResults"
            />
          </a-form-item>
        </div>
        <a-form-item label="Course" required>
          <a-select
            v-model:value="courseAdd.form.course"
            placeholder="Select course"
            show-search
            optionFilterProp="label"
            @change="handleCourseAddCourseChange"
          >
            <a-select-option
              v-for="course in quickCourseOptions"
              :key="course"
              :value="course"
              :label="course"
            >
              {{ course }}
            </a-select-option>
          </a-select>
        </a-form-item>
        <div class="quick-filter-grid">
          <a-form-item label="Day" required>
            <a-select v-model:value="courseAdd.form.day" placeholder="Select day" @change="clearCourseAddResults">
              <a-select-option v-for="day in courseAddDayOptions" :key="day" :value="day">
                {{ dayLabel(day) }}
              </a-select-option>
            </a-select>
          </a-form-item>
          <a-form-item label="Time">
            <a-select v-model:value="courseAdd.form.time" placeholder="Any time" allow-clear @change="clearCourseAddResults">
              <a-select-option v-for="time in courseAddTimeOptions" :key="time.id" :value="time.id">
                {{ time.label }}
              </a-select-option>
            </a-select>
          </a-form-item>
        </div>
        <a-button block :loading="courseAdd.searching" @click="findCourseAddSlots">Find Available Slots</a-button>

        <div v-if="courseAdd.results.length" class="quick-results">
          <div class="quick-results-title">Available rooms and times</div>
          <button
            v-for="slot in courseAdd.results"
            :key="slot.slot_key"
            type="button"
            class="quick-slot"
            :class="{ selected: courseAdd.selectedSlot?.slot_key === slot.slot_key, full: !isCourseAddSlotAvailable(slot) }"
            :disabled="!isCourseAddSlotAvailable(slot)"
            @click="selectCourseAddSlot(slot)"
          >
            <span class="quick-slot-main">
              <strong>{{ slot.title }}</strong>
              <small v-if="slot.new_class">New class</small>
              <span>{{ dayLabel(slot.day) }} {{ slot.time || '-' }} · {{ slot.room || 'Room TBD' }}</span>
              <small v-if="slot.conflict" class="course-add-conflict">{{ slot.conflict }}</small>
            </span>
            <span class="quick-slot-capacity">
              {{ slot.enrolled_count }}/{{ slot.capacity ?? '-' }}
              <small v-if="slot.conflict">Conflict</small>
              <small v-else-if="slot.available_seats !== null && slot.available_seats !== undefined">
                {{ Number(slot.available_seats) > 0 ? `${slot.available_seats} left` : 'Full' }}
              </small>
            </span>
          </button>
        </div>
        <a-empty v-else-if="courseAdd.searched" description="No matching class found" />
      </a-form>

      <template #footer>
        <div class="quick-drawer-footer">
          <a-button @click="closeCourseAdd">Cancel</a-button>
          <a-button
            type="primary"
            :loading="courseAdd.saving"
            :disabled="!courseAdd.selectedSlot"
            @click="saveCourseAdd"
          >
            Add course
          </a-button>
        </div>
      </template>
    </a-drawer>

    <a-drawer
      :visible="creationLog.visible"
      title="Student additions"
      placement="right"
      width="min(560px, 100vw)"
      @close="creationLog.visible = false"
    >
      <a-alert
        v-if="creationLog.rows.some((row) => !row.confirmed)"
        type="info"
        show-icon
        message="Older entries are request records; their success cannot be verified from the old log."
        class="creation-log-notice"
      />
      <a-table
        size="small"
        rowKey="id"
        :loading="creationLog.loading"
        :columns="creationLogColumns"
        :data-source="creationLog.rows"
        :scroll="{ x: 520 }"
        :pagination="{ pageSize: 10, showSizeChanger: false }"
      >
        <template #bodyCell="{ record, column }">
          <template v-if="column.key === 'student'">
            <span v-if="record.student_name">{{ record.student_name }} <small>#{{ record.student_id }}</small></span>
            <span v-else-if="record.student_id">Student #{{ record.student_id }} (deleted)</span>
            <span v-else>Not recorded</span>
          </template>
          <template v-if="column.key === 'source'">{{ creationSourceLabel(record.source) }}</template>
          <template v-if="column.key === 'status'">
            <a-tag :color="record.confirmed ? 'green' : 'default'">
              {{ record.confirmed ? 'Created' : 'Unverified' }}
            </a-tag>
          </template>
        </template>
      </a-table>
    </a-drawer>

    <a-modal
      :visible="importModal.visible"
      title="Import student comments"
      ok-text="Import"
      cancel-text="Cancel"
      :confirm-loading="importModal.loading"
      @cancel="closeImportComments"
      @ok="submitImportComments"
    >
      <div class="import-help">
        Upload an Excel or CSV file with headers. Supported formats include:
        <code>student_id,comment,created_time</code>
        or
        <code>student_name,class_date,course,lesson_progress,comment</code>.
      </div>
      <a-upload
        accept=".xlsx,.xlsm,.csv,application/vnd.openxmlformats-officedocument.spreadsheetml.sheet,text/csv"
        :before-upload="beforeImportFileUpload"
        :file-list="importModal.fileList"
        :max-count="1"
        @remove="removeImportFile"
      >
        <a-button>Select Excel / CSV File</a-button>
      </a-upload>
      <div class="import-fallback-label">Optional: paste CSV here if you do not want to select a file.</div>
      <a-textarea
        v-model:value="importModal.text"
        :rows="6"
        placeholder="student_name,parent_username,comment,created_time&#10;Ivy Demo,parent_02,Great focus in robotics,2026-05-18 16:30"
      />
      <div v-if="importModal.result" class="import-result">
        Imported {{ importModal.result.created_count }} comments.
        <span v-if="importModal.result.error_count">
          {{ importModal.result.error_count }} rows need review.
        </span>
      </div>
      <div v-if="importModal.result?.errors?.length" class="import-errors">
        <div v-for="error in importModal.result.errors.slice(0, 5)" :key="`${error.row}-${error.error}`">
          Row {{ error.row }}: {{ error.error }}
        </div>
      </div>
    </a-modal>

    <a-modal
      :visible="detail.visible"
      title="Student Detail"
      width="820px"
      :footer="null"
      @cancel="closeDetail"
    >
      <a-spin :spinning="detail.loading">
      <div class="detail-view">
        <div v-if="canManageStudents" class="detail-actions">
          <a-button type="primary" @click="openCourseAdd(detail.record)">Add course</a-button>
        </div>
        <div class="detail-row">
          <span class="detail-label">Student name</span>
          <span>{{ detail.record.name || '-' }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Age</span>
          <span>{{ detail.record.age || '-' }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Gender</span>
          <span>{{ detail.record.gender || '-' }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Parent</span>
          <span>
            {{ detail.record.parent_name || detail.record.parent_username || '-' }}
            <template v-if="detail.record.parent_username"> · @{{ detail.record.parent_username }}</template>
            <template v-if="detail.record.parent"> · User ID {{ detail.record.parent }}</template>
          </span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Phone</span>
          <span>{{ detail.record.phone || '-' }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Active terms</span>
          <span>{{ formatList(detail.record.active_terms) }}</span>
        </div>
        <div class="detail-row">
          <span class="detail-label">Remark</span>
          <span>{{ detail.record.remark || '-' }}</span>
        </div>
        <div v-if="detail.record.trial_packages?.length" class="detail-row detail-row-block">
          <span class="detail-label">Trial package</span>
          <div class="trial-package-list">
            <section
              v-for="trialPackage in detail.record.trial_packages"
              :key="trialPackage.trial_request_id"
              class="trial-package-item"
            >
              <div class="trial-package-head">
                <strong>{{ trialPackage.package_label || 'Trial' }}</strong>
                <div class="trial-package-statuses">
                  <a-tag :color="getTrialStatusColor(trialPackage.status)">
                    {{ formatTrialStatus(trialPackage.status) }}
                  </a-tag>
                  <a-tag v-if="trialPackage.source === 'admin'" :color="trialOutcomeColor(trialPackage.outcome_status)">
                    {{ trialOutcomeLabel(trialPackage.outcome_status) }}
                  </a-tag>
                </div>
                <a-button
                  v-if="canManageStudents && trialPackage.source === 'admin' && trialPackage.status === 'active' && trialPackage.trial_ended && trialPackage.outcome_status !== 'converted'"
                  size="small"
                  @click="openTrialOutcome(trialPackage)"
                >
                  Record outcome
                </a-button>
                <a-popconfirm
                  v-if="canManageStudents && trialPackage.source === 'admin' && trialPackage.status === 'active'"
                  title="Cancel this trial package?"
                  ok-text="Cancel package"
                  cancel-text="Keep"
                  @confirm="cancelTrialBooking(trialPackage.trial_request_id)"
                >
                  <a-button size="small" danger>Cancel trial</a-button>
                </a-popconfirm>
              </div>
              <div class="trial-course-list">
                <div
                  v-for="(course, courseIndex) in trialPackage.courses"
                  :key="course.session_id || `${course.category}-${courseIndex}`"
                  class="trial-course-row"
                  :class="{ 'trial-course-missing': !course.configured }"
                >
                  <div class="trial-course-main">
                    <strong>{{ course.category }}</strong>
                    <span v-if="course.configured">
                      {{ course.class_name }} | {{ course.scheduled_date || 'Date TBD' }} | {{ course.day }} {{ course.time }} | {{ course.room }}
                    </span>
                    <span v-else>Not selected</span>
                  </div>
                  <div v-if="trialPackage.source === 'admin' && course.session_id" class="trial-session-teacher">
                    <a-button
                      v-if="canManageStudents && course.can_reschedule"
                      size="small"
                      type="primary"
                      ghost
                      @click="openTrialReschedule(course)"
                    >
                      Reschedule
                    </a-button>
                    <a-select
                      v-if="canManageStudents"
                      v-model:value="course.teacher_name"
                      :options="trialTeacherOptions"
                      :loading="trialTeacherLoading"
                      show-search
                      option-filter-prop="label"
                      allow-clear
                      placeholder="Teacher (optional)"
                      style="width: 190px"
                    />
                    <span v-else>Teacher: {{ course.teacher_name || 'Not assigned' }}</span>
                    <a-button
                      v-if="canManageStudents"
                      size="small"
                      :loading="trialTeacherSavingId === course.session_id"
                      @click="saveTrialTeacher(course)"
                    >
                      Save teacher
                    </a-button>
                    <a-tag :color="trialBonusStatusColor(course.bonus_status)">
                      {{ trialBonusStatusLabel(course.bonus_status) }}
                    </a-tag>
                  </div>
                </div>
              </div>
            </section>
          </div>
        </div>
        <div class="detail-row detail-row-block">
          <span class="detail-label">All courses</span>
          <div class="course-history">
            <div
              v-for="course in detail.record.course_history"
              :key="course.order_id"
              class="course-history-item"
            >
              <div class="course-history-main">
                <strong>{{ course.class_name || '-' }}</strong>
                <div class="course-history-actions">
                  <a-tag :color="courseStatusColor(course.course_status)">
                    {{ course.course_status }}
                  </a-tag>
                  <a-button
                    v-if="canManageStudents && course.course_status === 'Active' && !course.upcoming_freeze"
                    type="link"
                    size="small"
                    @click="openCourseFreeze(course)"
                  >
                    Freeze course
                  </a-button>
                  <a-button
                    v-if="canManageStudents && (course.current_freeze || course.upcoming_freeze)"
                    type="link"
                    size="small"
                    @click="openCourseFreeze(course, course.current_freeze || course.upcoming_freeze)"
                  >
                    Edit freeze
                  </a-button>
                  <a-popconfirm
                    v-if="canManageStudents && course.current_freeze"
                    title="Resume this course today? The student will return to today's schedule."
                    ok-text="Resume now"
                    @confirm="finishCourseFreeze(course.current_freeze)"
                  >
                    <a-button type="link" size="small">Resume now</a-button>
                  </a-popconfirm>
                  <a-popconfirm
                    v-if="canManageStudents && course.upcoming_freeze"
                    title="Cancel this scheduled freeze?"
                    ok-text="Cancel freeze"
                    @confirm="finishCourseFreeze(course.upcoming_freeze)"
                  >
                    <a-button type="link" danger size="small">Cancel freeze</a-button>
                  </a-popconfirm>
                  <a-button
                    v-if="canManageStudents && ['Active', 'Frozen'].includes(course.course_status)"
                    type="link"
                    danger
                    size="small"
                    @click="openCourseEnd(course)"
                  >
                    End course
                  </a-button>
                </div>
              </div>
              <div class="course-history-meta">
                <span>Term: {{ course.term || '-' }}</span>
                <span>{{ course.day || '-' }} {{ course.time || '-' }}</span>
                <span>{{ course.room || '-' }}</span>
                <span>{{ course.start_date || '-' }} - {{ course.end_date || '-' }}</span>
              </div>
              <div v-if="course.freeze_history?.length" class="course-freeze-history">
                <div
                  v-for="freeze in course.freeze_history"
                  :key="freeze.id"
                  class="course-freeze-history-item"
                >
                  <a-tag :color="freezeStatusColor(freeze.display_status)">
                    {{ freeze.display_status }}
                  </a-tag>
                  <span>Freeze {{ freeze.start_date }} · Resume {{ freeze.resume_date }}</span>
                  <span v-if="freeze.reason" class="course-freeze-reason">{{ freeze.reason }}</span>
                </div>
              </div>
            </div>
            <span v-if="!detail.record.course_history || detail.record.course_history.length === 0">-</span>
          </div>
        </div>
        <div class="detail-row detail-row-block">
          <span class="detail-label">Absence / Leave History</span>
          <div class="absence-history">
            <div
              v-for="absence in detail.record.absence_records"
              :key="absence.record_key || `absence-${absence.adjustment_id}`"
              class="absence-history-item"
            >
              <div class="absence-history-main">
                <div>
                  <strong>{{ absence.class_name || '-' }}</strong>
                  <span class="absence-date">{{ absence.lesson_date || '-' }}</span>
                </div>
                <a-tag :color="getAbsenceStatusColor(absence.status)">
                  {{ formatAbsenceStatus(absence.status) }}
                </a-tag>
              </div>
              <div class="absence-history-meta">
                <span>Term: {{ absence.term || '-' }}</span>
                <span>{{ absence.day || '-' }} {{ absence.time || '-' }}</span>
                <span>Room: {{ absence.room || '-' }}</span>
                <span>Requested: {{ absence.created_time || '-' }}</span>
              </div>
              <p v-if="absence.reason" class="absence-reason">
                Reason: {{ absence.reason }}
              </p>
            </div>
            <span v-if="!detail.record.absence_records || detail.record.absence_records.length === 0">
              No absence records
            </span>
          </div>
        </div>
        <div class="detail-row detail-row-block">
          <span class="detail-label">Internal comments</span>
          <div class="comment-history">
            <div
              v-for="comment in visibleDetailComments"
              :key="comment.id"
              class="comment-history-item"
            >
              <div class="comment-meta">
                <strong>{{ comment.created_by || 'Administrator' }}</strong>
                <span>{{ comment.created_time }}</span>
              </div>
              <p>{{ comment.content }}</p>
            </div>
            <span v-if="!detail.record.comments || detail.record.comments.length === 0">
              No comments
            </span>
            <a-button
              v-if="detail.record.comments && detail.record.comments.length > 3"
              type="link"
              class="comment-toggle"
              @click="commentsExpanded = !commentsExpanded"
            >
              {{ commentsExpanded ? 'Hide old comments' : `Show ${detail.record.comments.length - 3} older comments` }}
            </a-button>
          </div>
        </div>
      </div>
      </a-spin>
    </a-modal>

    <a-modal
      v-model:visible="courseEnd.visible"
      :title="`End course · ${courseEnd.className}`"
      ok-text="End course"
      cancel-text="Cancel"
      :confirm-loading="courseEnd.saving"
      :ok-button-props="{ danger: true, disabled: !courseEnd.endDate }"
      @ok="saveCourseEnd"
      @cancel="closeCourseEnd"
    >
      <a-alert
        type="warning"
        show-icon
        message="Future classes after this date will be removed. Past attendance, comments, and course history will be kept."
        style="margin-bottom: 18px"
      />
      <a-form-item label="Last active date" required>
        <a-date-picker
          v-model:value="courseEnd.endDate"
          value-format="YYYY-MM-DD"
          :disabled-date="disableCourseEndDate"
          style="width: 100%"
        />
      </a-form-item>
    </a-modal>

    <a-modal
      v-model:visible="trialReschedule.visible"
      :title="`Reschedule trial · ${trialReschedule.course}`"
      width="680px"
      ok-text="Save new time"
      :confirm-loading="trialReschedule.saving"
      @ok="saveTrialReschedule"
    >
      <a-alert
        type="info"
        show-icon
        :message="`Current: ${trialReschedule.currentDate} · ${trialReschedule.currentTime} · ${trialReschedule.currentRoom}`"
        description="The course and teacher stay unchanged. Only this trial session will move."
        style="margin-bottom: 18px"
      />
      <div class="trial-booking-fields">
        <a-form-item label="Course">
          <a-input :value="trialReschedule.course" disabled />
        </a-form-item>
        <a-form-item label="New date" required>
          <a-date-picker
            v-model:value="trialReschedule.date"
            :disabled-date="disablePastTrialRescheduleDate"
            style="width: 100%"
            @change="loadTrialRescheduleOptions"
          />
        </a-form-item>
      </div>
      <a-form-item label="Booking method">
        <a-radio-group v-model:value="trialReschedule.mode" button-style="solid" @change="loadTrialRescheduleOptions">
          <a-radio-button value="existing">Existing class</a-radio-button>
          <a-radio-button value="flexible">Flexible trial slot</a-radio-button>
        </a-radio-group>
      </a-form-item>
      <a-form-item :label="trialReschedule.mode === 'flexible' ? 'New time and room' : 'New class, time and room'" required>
        <a-select
          v-model:value="trialReschedule.selectedKey"
          :loading="trialReschedule.loading"
          :disabled="!trialReschedule.date"
          show-search
          option-filter-prop="label"
          not-found-content="No matching classes"
          :options="trialReschedule.options.map((item) => ({
            value: item.option_key,
            label: trialRescheduleOptionLabel(item),
            disabled: item.remaining < 1 || item.student_conflict,
          }))"
          placeholder="Type to search course, time or room"
        />
        <div
          v-if="trialReschedule.loaded && !trialReschedule.loading && trialReschedule.date && !trialReschedule.options.length"
          class="trial-empty-help"
        >
          No available {{ trialReschedule.course }} time is configured for this date.
        </div>
        <div v-if="selectedTrialRescheduleOption?.teacher_confirmation_required" class="trial-teacher-warning">
          No regular class is running in this room at that time. Teacher confirmation is needed.
        </div>
      </a-form-item>
    </a-modal>

    <a-modal
      v-model:visible="courseFreeze.visible"
      :title="`${courseFreeze.freezeId ? 'Edit' : 'Freeze'} course · ${courseFreeze.className}`"
      ok-text="Save freeze"
      cancel-text="Cancel"
      :confirm-loading="courseFreeze.saving"
      :ok-button-props="{ disabled: !courseFreeze.startDate || !courseFreeze.resumeDate }"
      @ok="saveCourseFreeze"
      @cancel="closeCourseFreeze"
    >
      <a-alert
        type="info"
        show-icon
        message="The seat stays reserved. No lesson count or course end date will change. The student returns automatically on the resume date."
        style="margin-bottom: 18px"
      />
      <a-form-item label="Freeze from" required>
        <a-date-picker
          v-model:value="courseFreeze.startDate"
          value-format="YYYY-MM-DD"
          :disabled-date="disableCourseFreezeStartDate"
          style="width: 100%"
        />
      </a-form-item>
      <a-form-item label="Resume on" required>
        <a-date-picker
          v-model:value="courseFreeze.resumeDate"
          value-format="YYYY-MM-DD"
          :disabled-date="disableCourseFreezeResumeDate"
          style="width: 100%"
        />
      </a-form-item>
      <a-form-item label="Reason">
        <a-textarea
          v-model:value="courseFreeze.reason"
          :maxlength="500"
          :rows="3"
          placeholder="Optional reason for the temporary freeze"
        />
      </a-form-item>
    </a-modal>

    <a-modal
      v-model:visible="trialBooking.visible"
      title="New trial student"
      width="900px"
      ok-text="Book trial"
      :confirm-loading="trialBooking.saving"
      @ok="saveTrialBooking"
    >
      <div class="trial-booking-fields">
        <a-form-item label="Student name" required>
          <a-input v-model:value="trialBooking.studentName" :maxlength="30" placeholder="Student name" />
        </a-form-item>
        <a-form-item label="Age">
          <a-input-number v-model:value="trialBooking.age" :min="1" :max="99" style="width: 100%" />
        </a-form-item>
      </div>
      <a-form-item label="Parent account" extra="Optional. Link a parent account later if needed.">
        <a-select v-model:value="trialBooking.parentId" :options="quick.parentData" show-search option-filter-prop="label" allow-clear placeholder="Select parent" />
      </a-form-item>
      <a-form-item label="Trial package" required>
        <a-select
          v-model:value="trialBooking.packageType"
          :options="trialPackageTemplates.map((item) => ({ value: item.key, label: item.label }))"
          :loading="trialTemplatesLoading"
          @change="applyTrialPackageTemplate"
        />
      </a-form-item>
      <div v-for="(session, index) in trialBooking.sessions" :key="index" class="trial-booking-session">
        <strong>Session {{ index + 1 }} · {{ session.label }} · {{ session.duration }} minutes</strong>
        <div class="trial-booking-fields trial-session-fields">
          <a-form-item label="Subject">
            <a-select v-model:value="session.subject" :options="trialSubjects" :disabled="session.subjectLocked" @change="onTrialSubjectChange(index)" />
          </a-form-item>
          <a-form-item label="Date">
            <a-date-picker v-model:value="session.date" style="width: 100%" @change="loadTrialOptions(index)" />
          </a-form-item>
          <a-form-item label="Teacher">
            <a-select
              v-model:value="session.teacherName"
              :options="trialTeacherOptions"
              :loading="trialTeacherLoading"
              show-search
              option-filter-prop="label"
              allow-clear
              placeholder="Optional"
            />
          </a-form-item>
        </div>
        <a-form-item v-if="supportsFlexibleTrial(session.subject)" label="Booking method">
          <a-radio-group v-model:value="session.mode" button-style="solid" @change="loadTrialOptions(index)">
            <a-radio-button value="existing">Existing class</a-radio-button>
            <a-radio-button value="flexible">Flexible trial slot</a-radio-button>
          </a-radio-group>
        </a-form-item>
        <a-form-item :label="session.mode === 'flexible' ? 'Time and room' : 'Class, time and room'">
          <a-select
            v-model:value="session.selectedKey"
            :loading="session.loading"
            :disabled="!session.date"
            show-search
            option-filter-prop="label"
            not-found-content="No matching classes"
            :options="session.options.map((item) => ({
              value: item.option_key,
              label: getTrialOptionLabel(index, item),
              disabled: item.remaining < 1 || trialOptionConflicts(index, item),
            }))"
            :placeholder="session.mode === 'flexible' ? `Type to search a ${session.duration}-minute time and room` : 'Type to search course, time or room'"
            @change="onTrialClassChange(index)"
          />
          <div v-if="session.loaded && !session.loading && session.date && !session.options.length" class="trial-empty-help">
            <template v-if="session.mode === 'flexible'">
              No permitted room or school time is available for this date. Check Room Course Permissions or choose another date.
            </template>
            <template v-else>
              No {{ session.subject }} class is configured for {{ session.date.format('dddd') }}. Choose another date or use a flexible trial slot.
            </template>
          </div>
          <div v-else-if="trialUnavailableMessage(index)" class="trial-empty-help">
            {{ trialUnavailableMessage(index) }}
          </div>
          <div v-if="selectedTrialOption(session)?.teacher_confirmation_required" class="trial-teacher-warning">
            No regular class is running in this room at that time. Teacher confirmation is needed.
          </div>
        </a-form-item>
      </div>
      <a-form-item label="Note">
        <a-textarea v-model:value="trialBooking.note" :rows="2" :maxlength="500" />
      </a-form-item>
    </a-modal>

    <a-modal
      v-model:visible="trialOutcome.visible"
      title="Record trial outcome"
      ok-text="Save outcome"
      :confirm-loading="trialOutcome.saving"
      @ok="saveTrialOutcome"
    >
      <a-alert
        type="info"
        show-icon
        message="To record a successful conversion, close this dialog and use Add course. The formal enrollment will mark the trial as Converted automatically."
        style="margin-bottom: 16px"
      />
      <a-form-item label="Outcome" required>
        <a-select
          v-model:value="trialOutcome.status"
          :options="[
            { value: 'not_converted', label: 'Not converted' },
            { value: 'follow_up', label: 'Follow-up' },
          ]"
        />
      </a-form-item>
      <a-form-item label="Note">
        <a-textarea v-model:value="trialOutcome.note" :rows="3" :maxlength="500" placeholder="Optional reason or follow-up note" />
      </a-form-item>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { FormInstance, message } from 'ant-design-vue';
import dayjs, { Dayjs } from 'dayjs';
import { addCourseApi, availableSlotsApi, createApi, creationLogApi, deleteApi, detailApi, endCourseApi, expiryReportApi, freezeCourseApi, importCommentsApi, listApi, quickCreateApi, resumeCourseApi, saveRenewalPlanApi, teacherRenewalReportApi, updateApi } from '/@/api/admin/student';
import { listApi as listCourseCatalogApi } from '/@/api/admin/course';
import { listApi as listUserApi } from '/@/api/admin/user';
import { listApi as listTermApi } from '/@/api/admin/term';
import { listApi as listThingApi } from '/@/api/admin/thing';
import { listApi as listTimeApi } from '/@/api/admin/time';
import { templatesApi as trialTemplatesApi, teachersApi as trialTeachersApi, optionsApi as trialOptionsApi, reportApi as trialReportApi, createApi as createTrialApi, rescheduleApi as rescheduleTrialApi, updateTeacherApi, recordOutcomeApi, cancelApi as cancelTrialApi } from '/@/api/admin/trial-booking';
import { ADMIN_USER_ROLE } from '/@/store/constants';
import { useRoute, useRouter } from 'vue-router';
import { notifyScheduleDataChanged } from '/@/utils/schedule-sync';
import { uniqueTimeSlots } from '/@/utils/time-slots';

const route = useRoute();
const router = useRouter();
const canManageStudents = computed(() => localStorage.getItem(ADMIN_USER_ROLE) !== '2');

const trialSubjects = ['Robotics', 'Coding', 'AI', '3D', 'VEX IQ', 'VEX V5', 'Spark Maths', 'Tech Innovator']
  .map((value) => ({ value, label: value }));
type TrialSessionForm = {
  label: string;
  subject: string;
  course?: string;
  duration: number;
  startInterval: number;
  subjectLocked: boolean;
  date: Dayjs | null;
  mode: 'existing' | 'flexible';
  selectedKey: string | undefined;
  options: any[];
  loading: boolean;
  loaded: boolean;
  teacherName: string;
};
type TrialPackageTemplate = {
  key: string;
  label: string;
  sessions: Array<{
    label: string;
    subject: string;
    course?: string;
    duration: number;
    start_interval?: number;
    subject_locked: boolean;
  }>;
};
const trialPackageTemplates = ref<TrialPackageTemplate[]>([]);
const trialTemplatesLoading = ref(false);
const trialTeacherNames = ref<string[]>([]);
const trialTeacherLoading = ref(false);
const trialTeacherSavingId = ref<number | null>(null);
const newTrialSession = (spec: TrialPackageTemplate['sessions'][number]): TrialSessionForm => ({
  label: spec.label,
  subject: spec.subject,
  course: spec.course,
  duration: spec.duration,
  startInterval: spec.start_interval || 30,
  subjectLocked: !!spec.subject_locked,
  date: null, mode: 'existing', selectedKey: undefined, options: [], loading: false, loaded: false,
  teacherName: '',
});
const trialBooking = reactive({
  visible: false,
  saving: false,
  studentName: '',
  age: undefined as number | undefined,
  parentId: undefined as number | undefined,
  note: '',
  packageType: 'standard',
  sessions: [] as TrialSessionForm[],
});
const trialReportColumns = [
  { title: 'Student', key: 'student', width: 150, fixed: 'left' },
  { title: 'Trial package', dataIndex: 'package_label', key: 'package_label', width: 180 },
  { title: 'Sessions and teachers', key: 'sessions', width: 410 },
  { title: 'Outcome', key: 'outcome', width: 130 },
  { title: 'Formal course', dataIndex: 'converted_course', key: 'converted_course', width: 140 },
];
const trialReport = reactive({
  visible: false,
  loading: false,
  summary: {} as any,
  rows: [] as any[],
});
const expiryTermColumns = [
  { title: 'Term', dataIndex: 'term_title', key: 'term_title', width: 210 },
  { title: 'Term end', dataIndex: 'term_end_date', key: 'term_end_date', width: 120 },
  { title: 'Active students', dataIndex: 'active_students', key: 'active_students', width: 125 },
  { title: 'Active enrollments', dataIndex: 'active_enrollments', key: 'active_enrollments', width: 145 },
  { title: 'Expiring students', dataIndex: 'expiring_students', key: 'expiring_students', width: 135 },
  { title: 'Expiring enrollments', dataIndex: 'expiring_enrollments', key: 'expiring_enrollments', width: 155 },
  { title: 'Next expiry', dataIndex: 'next_expiry_date', key: 'next_expiry_date', width: 120 },
];
const expiryStudentColumns = [
  { title: 'Student', key: 'student', width: 170, fixed: 'left' },
  { title: 'Term', dataIndex: 'term_title', key: 'term_title', width: 180 },
  { title: 'Course', dataIndex: 'course', key: 'course', width: 140 },
  { title: 'Schedule', key: 'schedule', width: 230 },
  { title: 'Expiry date', dataIndex: 'expiry_date', key: 'expiry_date', width: 120 },
  { title: 'Remaining', key: 'days_remaining', width: 110 },
];
const expiryReport = reactive({
  visible: false,
  loading: false,
  days: 30,
  termId: undefined as number | undefined,
  asOfDate: '',
  summary: {} as any,
  terms: [] as any[],
  rows: [] as any[],
});
const filteredExpiryRows = computed(() => (
  expiryReport.termId
    ? expiryReport.rows.filter((row) => row.term_id === expiryReport.termId)
    : expiryReport.rows
));
const teacherRenewalSummaryColumns = [
  { title: 'Teacher', dataIndex: 'teacher_name', key: 'teacher_name', width: 150, fixed: 'left' },
  { title: 'Class rows', dataIndex: 'class_rows', key: 'class_rows', width: 105 },
  { title: 'Enrollments', dataIndex: 'enrollments', key: 'enrollments', width: 110 },
  { title: 'Distinct students', dataIndex: 'distinct_students', key: 'distinct_students', width: 135 },
  { title: 'Expiring students', dataIndex: 'expiring_students', key: 'expiring_students', width: 135 },
  { title: 'Expiring enrollments', dataIndex: 'expiring_enrollments', key: 'expiring_enrollments', width: 155 },
  { title: 'Renewed', dataIndex: 'renewed_students', key: 'renewed_students', width: 95 },
  { title: 'Planned', dataIndex: 'planned_students', key: 'planned_students', width: 95 },
  { title: 'Follow-up', dataIndex: 'needs_follow_up_students', key: 'needs_follow_up_students', width: 100 },
  { title: 'Not renewing', dataIndex: 'not_renewing_students', key: 'not_renewing_students', width: 115 },
];
const teacherRenewalDetailColumns = [
  { title: 'Student', key: 'student', width: 170, fixed: 'left' },
  { title: 'Teacher', dataIndex: 'teacher_name', key: 'teacher_name', width: 120 },
  { title: 'Course', dataIndex: 'course', key: 'course', width: 130 },
  { title: 'Schedule', key: 'schedule', width: 220 },
  { title: 'Expiry date', dataIndex: 'expiry_date', key: 'expiry_date', width: 120 },
  { title: 'Status', key: 'renewal_status', width: 170 },
  { title: 'Renewal plan', key: 'renewal_plan', width: 250 },
  { title: 'Renewal enrollment', key: 'renewal', width: 280 },
  { title: 'Operation', key: 'operation', width: 100, fixed: 'right' },
];
const teacherRenewalReport = reactive({
  visible: false,
  loading: false,
  days: 365,
  termId: undefined as number | undefined,
  teacherFilter: undefined as string | undefined,
  statusFilter: undefined as string | undefined,
  asOfDate: '',
  summary: {} as any,
  terms: [] as any[],
  teachers: [] as any[],
  rows: [] as any[],
});
const filteredTeacherRenewalRows = computed(() => teacherRenewalReport.rows.filter((row) => (
  (!teacherRenewalReport.teacherFilter || row.teacher_name === teacherRenewalReport.teacherFilter)
  && (!teacherRenewalReport.statusFilter || row.renewal_status === teacherRenewalReport.statusFilter)
)));
const renewalPlanEditor = reactive({
  visible: false,
  saving: false,
  hasExistingPlan: false,
  orderId: undefined as number | undefined,
  studentId: undefined as number | undefined,
  studentName: '',
  currentCourse: '',
  currentTeacher: '',
  status: 'same_course_same_teacher',
  plannedTermId: undefined as number | undefined,
  plannedCourse: '',
  plannedTeacher: '',
  followUpDate: undefined as string | undefined,
  note: '',
  terms: [] as any[],
  courses: [] as Array<{ value: string }>,
  teachers: [] as Array<{ value: string }>,
});
const renewalPlanNeedsDestination = computed(() => [
  'same_course_same_teacher', 'upgrade_same_teacher', 'renew_different',
].includes(renewalPlanEditor.status));
const trialOutcome = reactive({
  visible: false,
  saving: false,
  packageKey: '',
  status: 'not_converted',
  note: '',
});
const trialReschedule = reactive({
  visible: false,
  saving: false,
  loading: false,
  loaded: false,
  sessionId: undefined as number | undefined,
  studentId: undefined as number | undefined,
  course: '',
  subject: '',
  duration: 90,
  currentDate: '',
  currentTime: '',
  currentRoom: '',
  date: null as Dayjs | null,
  mode: 'existing' as 'existing' | 'flexible',
  selectedKey: undefined as string | undefined,
  options: [] as any[],
});

const trialCourseSubject = (course: string) => {
  if (['Creator', 'WeDo', 'Spike'].includes(course)) return 'Robotics';
  if (['Scratch JR', 'Scratch', 'Roblox', 'Python', 'Java'].includes(course)) return 'Coding';
  if (course === '3D Modelling') return '3D';
  return course;
};

const selectedTrialRescheduleOption = computed(() =>
  trialReschedule.options.find((item) => item.option_key === trialReschedule.selectedKey)
);

const disablePastTrialRescheduleDate = (current: Dayjs) =>
  Boolean(current && current.isBefore(dayjs().startOf('day')));

const trialRescheduleOptionLabel = (option: any) => {
  const availability = option.student_conflict
    ? 'Student time conflict'
    : option.remaining < 1
      ? 'Full'
      : `${option.remaining} seats left`;
  const teacherStatus = option.teacher_confirmation_required ? ' · Teacher confirmation needed' : '';
  return `${option.course} · ${option.start}-${option.end} · ${option.room} · ${availability}${teacherStatus}`;
};

const applyTrialPackageTemplate = () => {
  const template = trialPackageTemplates.value.find((item) => item.key === trialBooking.packageType);
  trialBooking.sessions = (template?.sessions || []).map(newTrialSession);
};

const selectedTrialOption = (session: TrialSessionForm) =>
  session.options.find((item) => item.option_key === session.selectedKey);

const flexibleTrialSubjects = new Set(trialSubjects.map((item) => item.value));
const supportsFlexibleTrial = (subject: string) => flexibleTrialSubjects.has(subject);

const trialTimesOverlap = (first: any, second: any) =>
  Boolean(first && second && first.start < second.end && second.start < first.end);

const trialOptionConflicts = (index: number, option: any) => {
  const session = trialBooking.sessions[index];
  if (!session.date) return false;
  return trialBooking.sessions.some((other, otherIndex) => {
    if (otherIndex === index || !other.date || !other.selectedKey) return false;
    if (other.date.format('YYYY-MM-DD') !== session.date!.format('YYYY-MM-DD')) return false;
    return trialTimesOverlap(option, selectedTrialOption(other));
  });
};

const trialUnavailableMessage = (index: number) => {
  const session = trialBooking.sessions[index];
  if (!session.loaded || session.loading || !session.options.length) return '';
  if (session.options.some((option) => option.remaining > 0 && !trialOptionConflicts(index, option))) return '';

  const conflictingSessionIndex = trialBooking.sessions.findIndex((other, otherIndex) =>
    otherIndex !== index &&
    Boolean(other.date && other.selectedKey && session.date) &&
    other.date!.format('YYYY-MM-DD') === session.date!.format('YYYY-MM-DD') &&
    session.options.some((option) => trialTimesOverlap(option, selectedTrialOption(other)))
  );
  if (conflictingSessionIndex >= 0) {
    const other = selectedTrialOption(trialBooking.sessions[conflictingSessionIndex]);
    return `All available ${session.subject} times conflict with Session ${conflictingSessionIndex + 1} (${other.start}-${other.end}). Choose an earlier time for that session or use another date.`;
  }
  return `All available ${session.subject} times are full. Choose another date or booking method.`;
};

const getTrialOptionLabel = (index: number, option: any) => {
  const status = option.remaining < 1
    ? 'Full'
    : trialOptionConflicts(index, option)
      ? 'Time conflict with the other session'
      : `${option.remaining} seats left`;
  const teacherStatus = option.teacher_confirmation_required ? ' · Teacher confirmation needed' : '';
  return `${option.course} · ${option.start}-${option.end} · ${option.room} · ${status}${teacherStatus}`;
};

const onTrialClassChange = (index: number) => {
  const session = trialBooking.sessions[index];
  const option = selectedTrialOption(session);
  if (option && trialOptionConflicts(index, option)) {
    session.selectedKey = undefined;
    message.warning('The two trial sessions cannot overlap on the same date');
  }
};

const onTrialSubjectChange = (index: number) => {
  const session = trialBooking.sessions[index];
  if (!supportsFlexibleTrial(session.subject)) session.mode = 'existing';
  loadTrialOptions(index);
};

const trialSessionsConflict = () => {
  return trialBooking.sessions.some((first, firstIndex) =>
    trialBooking.sessions.some((second, secondIndex) =>
      secondIndex > firstIndex &&
      Boolean(first.date && second.date) &&
      first.date!.format('YYYY-MM-DD') === second.date!.format('YYYY-MM-DD') &&
      trialTimesOverlap(selectedTrialOption(first), selectedTrialOption(second))
    )
  );
};

const loadTrialTeacherOptions = async () => {
  if (trialTeacherLoading.value || trialTeacherNames.value.length) return;
  trialTeacherLoading.value = true;
  try {
    const response = await trialTeachersApi();
    if (response.code !== 0) throw new Error(response.msg || 'Could not load trial teachers');
    trialTeacherNames.value = response.data || [];
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load trial teachers');
  } finally {
    trialTeacherLoading.value = false;
  }
};

const openTrialBooking = async () => {
  trialBooking.studentName = '';
  trialBooking.age = undefined;
  trialBooking.parentId = undefined;
  trialBooking.note = '';
  trialBooking.packageType = 'standard';
  trialBooking.sessions = [];
  trialBooking.visible = true;
  trialTemplatesLoading.value = true;
  void loadTrialTeacherOptions();
  try {
    if (!trialPackageTemplates.value.length) {
      const templatesResponse = await trialTemplatesApi();
      if (templatesResponse.code !== 0) throw new Error(templatesResponse.msg || 'Could not load trial packages');
      trialPackageTemplates.value = templatesResponse.data || [];
    }
    applyTrialPackageTemplate();
    if (!quick.parentData.length) {
      const response = await listUserApi({});
      quick.parentData = (response.data || [])
        .filter((item: any) => item.role === '1')
        .map((item: any) => ({ value: item.id, label: `${item.nickname || item.username} · @${item.username} · ID ${item.id}` }));
    }
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load trial booking options');
  } finally {
    trialTemplatesLoading.value = false;
  }
};

const loadTrialOptions = async (index: number) => {
  const session = trialBooking.sessions[index];
  session.selectedKey = undefined;
  session.options = [];
  session.loaded = false;
  if (!session.date || !session.subject) return;
  const queryDate = session.date.format('YYYY-MM-DD');
  const querySubject = session.subject;
  session.loading = true;
  try {
    const queryMode = session.mode;
    const response = await trialOptionsApi({
      subject: querySubject,
      date: queryDate,
      mode: queryMode,
      duration: session.duration,
      course: session.course,
      start_interval: session.startInterval,
    });
    if (session.date?.format('YYYY-MM-DD') === queryDate && session.subject === querySubject && session.mode === queryMode) {
      if (response.code !== 0) throw new Error(response.msg || 'Could not load classes');
      session.options = response.data || [];
      session.loaded = true;
    }
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load classes');
  } finally {
    session.loading = false;
  }
};

const loadTrialRescheduleOptions = async () => {
  trialReschedule.selectedKey = undefined;
  trialReschedule.options = [];
  trialReschedule.loaded = false;
  if (!trialReschedule.date || !trialReschedule.sessionId || !trialReschedule.studentId) return;
  const queryDate = trialReschedule.date.format('YYYY-MM-DD');
  const queryMode = trialReschedule.mode;
  trialReschedule.loading = true;
  try {
    const response = await trialOptionsApi({
      subject: trialReschedule.subject,
      date: queryDate,
      mode: queryMode,
      duration: trialReschedule.duration,
      course: trialReschedule.course,
      student_id: trialReschedule.studentId,
      session_id: trialReschedule.sessionId,
    });
    if (
      trialReschedule.date?.format('YYYY-MM-DD') === queryDate
      && trialReschedule.mode === queryMode
    ) {
      if (response.code !== 0) throw new Error(response.msg || 'Could not load trial times');
      trialReschedule.options = response.data || [];
      trialReschedule.loaded = true;
    }
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load trial times');
  } finally {
    trialReschedule.loading = false;
  }
};

const openTrialReschedule = (course: any) => {
  trialReschedule.sessionId = course.session_id;
  trialReschedule.studentId = detail.record.id;
  trialReschedule.course = course.class_name;
  trialReschedule.subject = trialCourseSubject(course.class_name);
  trialReschedule.duration = course.duration || 90;
  trialReschedule.currentDate = course.scheduled_date || '';
  trialReschedule.currentTime = course.time || '';
  trialReschedule.currentRoom = course.room || '';
  trialReschedule.date = course.scheduled_date ? dayjs(course.scheduled_date) : null;
  trialReschedule.mode = course.booking_mode === 'flexible' ? 'flexible' : 'existing';
  trialReschedule.selectedKey = undefined;
  trialReschedule.options = [];
  trialReschedule.loaded = false;
  trialReschedule.visible = true;
  void loadTrialRescheduleOptions();
};

const saveTrialReschedule = async () => {
  const option = selectedTrialRescheduleOption.value;
  if (!trialReschedule.sessionId || !trialReschedule.date || !option) {
    message.warning('Select the new date and time');
    return;
  }
  trialReschedule.saving = true;
  try {
    const data = trialReschedule.mode === 'flexible'
      ? {
          session_id: trialReschedule.sessionId,
          date: trialReschedule.date.format('YYYY-MM-DD'),
          mode: 'flexible',
          room_id: option.room_id,
          start: option.start,
        }
      : {
          session_id: trialReschedule.sessionId,
          date: trialReschedule.date.format('YYYY-MM-DD'),
          mode: 'existing',
          lesson_id: option.lesson_id,
          start: option.start,
        };
    const response = await rescheduleTrialApi(data);
    if (response.code !== 0) throw new Error(response.msg || 'Could not reschedule trial');
    trialReschedule.visible = false;
    notifyScheduleDataChanged();
    message.success('Trial session rescheduled');
    if (detail.record.id) await loadStudentDetail(detail.record.id);
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not reschedule trial');
  } finally {
    trialReschedule.saving = false;
  }
};

const saveTrialBooking = async () => {
  if (!trialBooking.studentName.trim()) {
    message.warning('Enter the new student name');
    return;
  }
  if (trialBooking.sessions.some((session) => !session.date || !session.selectedKey)) {
    message.warning('Select the date and class for every session');
    return;
  }
  if (trialSessionsConflict()) {
    message.warning('Trial sessions cannot overlap on the same date');
    return;
  }
  trialBooking.saving = true;
  try {
    const response = await createTrialApi({
      student_name: trialBooking.studentName.trim(),
      age: trialBooking.age,
      parent_id: trialBooking.parentId,
      note: trialBooking.note,
      package_type: trialBooking.packageType,
      sessions: trialBooking.sessions.map((session) => {
        const option = selectedTrialOption(session);
        return session.mode === 'flexible'
          ? {
              mode: 'flexible',
              subject: session.subject,
              course: option.course,
              date: session.date!.format('YYYY-MM-DD'),
              room_id: option.room_id,
              start: option.start,
              teacher_name: session.teacherName.trim(),
            }
          : {
              mode: 'existing',
              subject: session.subject,
              date: session.date!.format('YYYY-MM-DD'),
              lesson_id: option.lesson_id,
              start: option.start,
              teacher_name: session.teacherName.trim(),
            };
      }),
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not book trial');
    notifyScheduleDataChanged();
    message.success('Trial student and package created');
    trialBooking.visible = false;
    getDataList();
    handleView({ id: response.data.student_id });
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not book trial');
  } finally {
    trialBooking.saving = false;
  }
};

const cancelTrialBooking = async (packageKey: string) => {
  try {
    const response = await cancelTrialApi(packageKey);
    if (response.code !== 0) throw new Error(response.msg || 'Could not cancel trial');
    notifyScheduleDataChanged();
    message.success('Trial package canceled');
    if (detail.record.id) await loadStudentDetail(detail.record.id);
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not cancel trial');
  }
};

const openTrialReport = async () => {
  trialReport.visible = true;
  trialReport.loading = true;
  try {
    const response = await trialReportApi();
    if (response.code !== 0) throw new Error(response.msg || 'Could not load trial report');
    trialReport.summary = response.data?.summary || {};
    trialReport.rows = response.data?.rows || [];
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load trial report');
  } finally {
    trialReport.loading = false;
  }
};

const openTrialReportStudent = (record: any) => {
  trialReport.visible = false;
  handleView({ id: record.student_id });
};

const loadExpiryReport = async () => {
  expiryReport.loading = true;
  try {
    const response = await expiryReportApi({ days: expiryReport.days });
    if (response.code !== 0) throw new Error(response.msg || 'Could not load expiry report');
    expiryReport.asOfDate = response.data?.as_of_date || '';
    expiryReport.summary = response.data?.summary || {};
    expiryReport.terms = response.data?.terms || [];
    expiryReport.rows = response.data?.rows || [];
    if (expiryReport.termId && !expiryReport.terms.some((term) => term.term_id === expiryReport.termId)) {
      expiryReport.termId = undefined;
    }
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load expiry report');
  } finally {
    expiryReport.loading = false;
  }
};

const openExpiryReport = async () => {
  expiryReport.visible = true;
  await loadExpiryReport();
};

const openExpiryReportStudent = (record: any) => {
  expiryReport.visible = false;
  handleView({ id: record.student_id });
};

const expiryDaysColor = (days: number) => {
  if (days <= 7) return 'red';
  if (days <= 30) return 'orange';
  return 'blue';
};

const loadTeacherRenewalReport = async () => {
  teacherRenewalReport.loading = true;
  try {
    const response = await teacherRenewalReportApi({
      days: teacherRenewalReport.days,
      term_id: teacherRenewalReport.termId,
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not load teacher renewal report');
    teacherRenewalReport.asOfDate = response.data?.as_of_date || '';
    teacherRenewalReport.summary = response.data?.summary || {};
    teacherRenewalReport.terms = response.data?.terms || [];
    teacherRenewalReport.teachers = response.data?.teachers || [];
    teacherRenewalReport.rows = response.data?.rows || [];
    teacherRenewalReport.termId = response.data?.selected_term_id || undefined;
    if (teacherRenewalReport.teacherFilter && !teacherRenewalReport.teachers.some(
      (teacher) => teacher.teacher_name === teacherRenewalReport.teacherFilter,
    )) {
      teacherRenewalReport.teacherFilter = undefined;
    }
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load teacher renewal report');
  } finally {
    teacherRenewalReport.loading = false;
  }
};

const openTeacherRenewalReport = async () => {
  teacherRenewalReport.visible = true;
  await loadTeacherRenewalReport();
};

const openTeacherRenewalStudent = (record: any) => {
  teacherRenewalReport.visible = false;
  handleView({ id: record.student_id });
};

const renewalStatusLabel = (status: string) => ({
  renewed_same_course: 'Renewed · same course',
  renewed_other_course: 'Renewed · other course',
  pending: 'Pending expiry',
  not_renewed: 'Expired · not renewed',
}[status] || status || '-');

const renewalStatusColor = (status: string) => {
  if (status === 'renewed_same_course' || status === 'renewed_other_course') return 'green';
  if (status === 'not_renewed') return 'red';
  return 'orange';
};

const renewalPlanLabel = (status: string) => ({
  same_course_same_teacher: 'Same course · same teacher',
  upgrade_same_teacher: 'Upgrade · same teacher',
  renew_different: 'Different class / teacher',
  follow_up: 'Follow up later',
  not_renewing: 'Not renewing',
}[status] || status || '-');

const renewalPlanColor = (status: string) => ({
  same_course_same_teacher: 'blue',
  upgrade_same_teacher: 'purple',
  renew_different: 'cyan',
  follow_up: 'orange',
  not_renewing: 'red',
}[status] || 'default');

const loadRenewalPlanOptions = async () => {
  try {
    const [termResponse, courseResponse] = await Promise.all([
      listTermApi({}),
      listCourseCatalogApi({}),
    ]);
    renewalPlanEditor.terms = termResponse?.data || [];
    renewalPlanEditor.courses = (courseResponse?.data || []).map((course: any) => ({
      value: course.title,
    }));
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not load renewal options');
  }
};

const openRenewalPlan = async (record: any) => {
  const plan = record.renewal_plan;
  renewalPlanEditor.orderId = record.order_id;
  renewalPlanEditor.studentId = record.student_id;
  renewalPlanEditor.studentName = record.student_name;
  renewalPlanEditor.currentCourse = record.course;
  renewalPlanEditor.currentTeacher = record.teacher_name === 'Unassigned' ? '' : record.teacher_name;
  renewalPlanEditor.hasExistingPlan = !!plan;
  renewalPlanEditor.status = plan?.status || 'same_course_same_teacher';
  renewalPlanEditor.plannedTermId = plan?.planned_term_id || undefined;
  renewalPlanEditor.plannedCourse = plan?.planned_course || record.course || '';
  renewalPlanEditor.plannedTeacher = plan?.planned_teacher || renewalPlanEditor.currentTeacher;
  renewalPlanEditor.followUpDate = plan?.follow_up_date || undefined;
  renewalPlanEditor.note = plan?.note || '';
  const teacherNames = new Set(
    teacherRenewalReport.teachers
      .map((teacher) => teacher.teacher_name)
      .filter((name) => name && name !== 'Unassigned'),
  );
  if (renewalPlanEditor.currentTeacher) teacherNames.add(renewalPlanEditor.currentTeacher);
  renewalPlanEditor.teachers = Array.from(teacherNames).sort().map((value) => ({ value }));
  renewalPlanEditor.visible = true;
  if (!renewalPlanEditor.terms.length || !renewalPlanEditor.courses.length) {
    await loadRenewalPlanOptions();
  }
};

const closeRenewalPlan = () => {
  if (!renewalPlanEditor.saving) renewalPlanEditor.visible = false;
};

const renewalFollowUpDateValue = () => {
  if (!renewalPlanEditor.followUpDate) return '';
  return dayjs(renewalPlanEditor.followUpDate).format('YYYY-MM-DD');
};

const saveRenewalPlan = async () => {
  if (!renewalPlanEditor.orderId || !renewalPlanEditor.studentId) return;
  if (renewalPlanEditor.status === 'upgrade_same_teacher' && !renewalPlanEditor.plannedCourse.trim()) {
    message.warning('Select the upgraded course');
    return;
  }
  if (
    renewalPlanEditor.status === 'renew_different'
    && !renewalPlanEditor.plannedCourse.trim()
    && !renewalPlanEditor.plannedTeacher.trim()
  ) {
    message.warning('Enter the planned course or teacher');
    return;
  }
  renewalPlanEditor.saving = true;
  try {
    const response = await saveRenewalPlanApi({
      order_id: renewalPlanEditor.orderId,
      student_id: renewalPlanEditor.studentId,
      status: renewalPlanEditor.status,
      planned_term_id: renewalPlanEditor.plannedTermId,
      planned_course: renewalPlanNeedsDestination.value ? renewalPlanEditor.plannedCourse.trim() : '',
      planned_teacher: renewalPlanNeedsDestination.value ? renewalPlanEditor.plannedTeacher.trim() : '',
      follow_up_date: renewalPlanEditor.status === 'follow_up' ? renewalFollowUpDateValue() : '',
      note: renewalPlanEditor.note.trim(),
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not save renewal plan');
    message.success('Renewal plan saved');
    renewalPlanEditor.visible = false;
    await loadTeacherRenewalReport();
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not save renewal plan');
  } finally {
    renewalPlanEditor.saving = false;
  }
};

const clearRenewalPlan = async () => {
  if (!renewalPlanEditor.orderId || !renewalPlanEditor.studentId) return;
  renewalPlanEditor.saving = true;
  try {
    const response = await saveRenewalPlanApi({
      order_id: renewalPlanEditor.orderId,
      student_id: renewalPlanEditor.studentId,
      status: '',
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not clear renewal plan');
    message.success('Renewal plan cleared');
    renewalPlanEditor.visible = false;
    await loadTeacherRenewalReport();
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not clear renewal plan');
  } finally {
    renewalPlanEditor.saving = false;
  }
};

const openTrialOutcome = (trialPackage: any) => {
  trialOutcome.packageKey = trialPackage.trial_request_id;
  trialOutcome.status = trialPackage.outcome_status === 'follow_up' ? 'follow_up' : 'not_converted';
  trialOutcome.note = trialPackage.outcome_note || '';
  trialOutcome.visible = true;
};

const saveTrialOutcome = async () => {
  if (!trialOutcome.packageKey || !trialOutcome.status) return;
  trialOutcome.saving = true;
  try {
    const response = await recordOutcomeApi(
      trialOutcome.packageKey,
      trialOutcome.status,
      trialOutcome.note.trim(),
    );
    if (response.code !== 0) throw new Error(response.msg || 'Could not save trial outcome');
    trialOutcome.visible = false;
    message.success('Trial outcome saved');
    if (detail.record.id) await loadStudentDetail(detail.record.id);
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not save trial outcome');
  } finally {
    trialOutcome.saving = false;
  }
};

const creationLogColumns = [
  { title: 'Toronto time', dataIndex: 'created_time', key: 'created_time', width: 145 },
  { title: 'Student', key: 'student', width: 160 },
  { title: 'Source', key: 'source', width: 105 },
  { title: 'Result', key: 'status', width: 110 },
];
const creationLog = reactive({
  visible: false,
  loading: false,
  rows: [] as any[],
});
const creationSourceLabel = (source: string) => ({
  admin_quick: 'Quick Add',
  admin: 'Admin New',
  admin_trial: 'Trial student',
  parent: 'Parent',
} as Record<string, string>)[source] || 'Other';

const openCreationLog = async () => {
  if (!canManageStudents.value) return;
  creationLog.visible = true;
  creationLog.loading = true;
  try {
    const response = await creationLogApi();
    creationLog.rows = response.data || [];
  } catch (error: any) {
    message.error(error?.msg || 'Failed to load student additions');
  } finally {
    creationLog.loading = false;
  }
};

const columns = reactive([
  {
    title: 'No.',
    dataIndex: 'index',
    key: 'index',
    align: 'center',
    width: 80,
  },
  {
    title: 'Student name',
    dataIndex: 'name',
    key: 'name',
    align: 'center',
    width: 260,
  },
  {
    title: 'Age',
    dataIndex: 'age',
    key: 'age',
    align: 'center',
    width: 90,
  },
  {
    title: 'Parent',
    dataIndex: 'parent',
    key: 'parent',
    align: 'left',
    width: 250,
  },
  {
    title: 'Active Classes',
    dataIndex: 'active_classes',
    key: 'active_classes',
    align: 'center',
    width: 520,
  },
  {
    title: 'Absences',
    dataIndex: 'absence_records',
    key: 'absences',
    align: 'center',
    width: 100,
  },
  {
    title: 'Operation',
    dataIndex: 'action',
    key: 'operation',
    align: 'center',
    fixed: 'right',
    width: 270,
  },
]);

const data = reactive({
  studentList: [],
  loading: false,
  keyword: '',
  selectedRowKeys: [] as any[],
  pageSize: 10,
  page: 1,
});

const modal = reactive({
  visible: false,
  editFlag: false,
  title: '',
  parentData: [] as any[],
  form: {
    id: undefined,
    name: undefined,
    age: undefined,
    gender: undefined,
    parent: undefined,
    remark: undefined,
  },
  rules: {
    name: [{ required: true, message: 'Please enter student name', trigger: 'change' }],
  },
});

const detail = reactive({
  visible: false,
  loading: false,
  record: {} as any,
});
const commentsExpanded = ref(false);
const trialTeacherOptions = computed(() => {
  return trialTeacherNames.value.map((value) => ({ value, label: value }));
});

const courseEnd = reactive({
  visible: false,
  saving: false,
  orderId: undefined as number | undefined,
  className: '',
  startDate: undefined as string | undefined,
  currentEndDate: undefined as string | undefined,
  endDate: undefined as string | undefined,
});

const courseFreeze = reactive({
  visible: false,
  saving: false,
  freezeId: undefined as number | undefined,
  orderId: undefined as number | undefined,
  className: '',
  courseStartDate: undefined as string | undefined,
  courseEndDate: undefined as string | undefined,
  startDate: undefined as string | undefined,
  resumeDate: undefined as string | undefined,
  reason: '',
});

const importModal = reactive({
  visible: false,
  loading: false,
  file: null as any,
  fileList: [] as any[],
  text: '',
  result: null as any,
});

const quick = reactive({
  visible: false,
  searching: false,
  saving: false,
  searched: false,
  parentData: [] as any[],
  terms: [] as any[],
  things: [] as any[],
  times: [] as any[],
  courses: [] as any[],
  results: [] as any[],
  selectedSlot: null as any,
  form: {
    name: '',
    age: undefined as number | undefined,
    gender: undefined as string | undefined,
    parent: undefined as number | undefined,
    remark: '',
    term: undefined as number | undefined,
    startDate: undefined as string | undefined,
    endDate: undefined as string | undefined,
    course: undefined as string | undefined,
    day: undefined as string | undefined,
    time: undefined as number | undefined,
    thing: undefined as number | undefined,
  },
});
const quickResultsSection = ref<HTMLElement | null>(null);

const courseAdd = reactive({
  visible: false,
  searching: false,
  saving: false,
  searched: false,
  studentId: undefined as number | undefined,
  studentName: '',
  results: [] as any[],
  selectedSlot: null as any,
  form: {
    term: undefined as number | undefined,
    startDate: undefined as string | undefined,
    endDate: undefined as string | undefined,
    course: undefined as string | undefined,
    day: undefined as string | undefined,
    time: undefined as number | undefined,
  },
});

const myform = ref<FormInstance>();

const dayLabels: Record<string, string> = {
  Mon: 'Monday',
  Tue: 'Tuesday',
  Wed: 'Wednesday',
  Thu: 'Thursday',
  Fri: 'Friday',
  Sat: 'Saturday',
  Sun: 'Sunday',
};

const dayLabel = (day: string | undefined) => dayLabels[day || ''] || day || '-';

const quickCourseOptions = computed(() => {
  return quick.courses.filter(course => course.active).map(course => course.title);
});

const quickDayOptions = computed(() => {
  return [...new Set(
    quick.things
      .filter((thing: any) => String(thing.status) !== '1')
      .map((thing: any) => thing.day)
      .filter(Boolean),
  )];
});

const quickTimeOptions = computed(() => {
  const times = quick.times.map((time: any) => ({ id: time.id, label: time.time }));
  return uniqueTimeSlots(times.map((item) => ({ ...item, time: String(item.label) })))
    .map((item) => ({ ...item, label: item.time }));
});

const courseAddDayOptions = computed(() => {
  return [...new Set(
    quick.things
      .filter((thing: any) => String(thing.status) !== '1')
      .map((thing: any) => thing.day)
      .filter(Boolean),
  )];
});

const courseAddTimeOptions = computed(() => {
  const times = quick.times.map((time: any) => ({ id: time.id, label: time.time }));
  return uniqueTimeSlots(times.map((item) => ({ ...item, time: String(item.label) })))
    .map((item) => ({ ...item, label: item.time }));
});

onMounted(() => {
  loadRouteState();
});

watch(
  () => route.query.id,
  () => loadRouteState(),
);

const loadRouteState = () => {
  const studentId = Number(route.query.id);
  if (studentId > 0) {
    loadStudentDetail(studentId);
    return;
  }
  detail.visible = false;
  getDataList();
};

const formatList = (value: string[] | undefined) => {
  if (!value || value.length === 0) {
    return '-';
  }
  return value.join(', ');
};

const formatAbsenceStatus = (status: string | undefined) => {
  const labels: Record<string, string> = {
    pending: 'Pending',
    approved: 'Approved',
    makeup_available: 'Makeup available',
    completed: 'Completed',
    rejected: 'Rejected',
    canceled: 'Canceled',
    marked_absent: 'Marked absent',
    sick_leave: 'Sick leave',
    sick_leave_reverted: 'Sick leave reverted',
  };
  return labels[status || ''] || status || 'Unknown';
};

const getAbsenceStatusColor = (status: string | undefined) => {
  const colors: Record<string, string> = {
    pending: 'orange',
    approved: 'blue',
    makeup_available: 'cyan',
    completed: 'green',
    rejected: 'red',
    canceled: 'default',
    marked_absent: 'red',
    sick_leave: 'volcano',
    sick_leave_reverted: 'default',
  };
  return colors[status || ''] || 'default';
};

const formatTrialStatus = (status: string | undefined) => {
  const labels: Record<string, string> = {
    pending: 'Pending payment',
    approved: 'Approved',
    scheduled: 'Scheduled',
    rejected: 'Rejected',
    canceled: 'Canceled',
  };
  return labels[status || ''] || status || 'Trial';
};

const getTrialStatusColor = (status: string | undefined) => {
  const colors: Record<string, string> = {
    pending: 'orange',
    approved: 'blue',
    scheduled: 'purple',
    rejected: 'red',
    canceled: 'default',
  };
  return colors[status || ''] || 'purple';
};

const trialBonusStatusLabel = (status: string | undefined) => ({
  eligible: 'Bonus eligible',
  teacher_required: 'Teacher needed for bonus',
  not_eligible: 'Not converted',
} as Record<string, string>)[status || ''] || 'Not converted';

const trialBonusStatusColor = (status: string | undefined) => ({
  eligible: 'green',
  teacher_required: 'orange',
  not_eligible: 'default',
} as Record<string, string>)[status || ''] || 'default';

const trialOutcomeLabel = (status: string | undefined) => ({
  pending: 'Pending outcome',
  converted: 'Converted',
  not_converted: 'Not converted',
  follow_up: 'Follow-up',
} as Record<string, string>)[status || ''] || 'Pending outcome';

const trialOutcomeColor = (status: string | undefined) => ({
  pending: 'default',
  converted: 'green',
  not_converted: 'red',
  follow_up: 'orange',
} as Record<string, string>)[status || ''] || 'default';

const formatConversionRate = (rate: number | null | undefined) => (
  rate === null || rate === undefined ? 'No decisions' : `${rate.toFixed(1)}%`
);

const visibleDetailComments = computed(() => {
  const comments = detail.record.comments || [];
  return commentsExpanded.value ? comments : comments.slice(0, 3);
});

const getDataList = () => {
  data.loading = true;
  listApi({
    keyword: data.keyword,
  })
    .then((res) => {
      data.loading = false;
      res.data.forEach((item: any, index: any) => {
        item.index = index + 1;
      });
      data.studentList = res.data;
    })
    .catch((err) => {
      data.loading = false;
      message.error(err.msg || 'Operation Failed');
    });
};

const getParentDataList = () => {
  if (!canManageStudents.value) {
    return;
  }
  listUserApi({})
    .then((res) => {
      modal.parentData = res.data
        .filter((item: any) => item.role === '1')
        .map((item: any) => ({
          value: item.id,
          label: `${item.nickname || item.username} · @${item.username} · ID ${item.id}${item.mobile ? ` · ${item.mobile}` : ''}`,
        }));
    })
    .catch((err) => {
      message.error(err.msg || 'Failed to load parents');
    });
};

const onSearchChange = (e: any) => {
  data.keyword = e?.target?.value || '';
};

const onSearch = (value?: string) => {
  if (typeof value === 'string') {
    data.keyword = value.trim();
  }
  data.page = 1;
  getDataList();
};

const rowSelection = ref({
  onChange: (selectedRowKeys: (string | number)[]) => {
    data.selectedRowKeys = selectedRowKeys;
  },
});

const resetForm = () => {
  for (const key in modal.form) {
    modal.form[key] = undefined;
  }
  myform.value?.resetFields();
};

const handleAdd = () => {
  if (!canManageStudents.value) {
    return;
  }
  if (!modal.parentData.length) {
    getParentDataList();
  }
  resetForm();
  modal.visible = true;
  modal.editFlag = false;
  modal.title = 'New Student';
};

const resetQuickForm = () => {
  quick.form.name = '';
  quick.form.age = undefined;
  quick.form.gender = undefined;
  quick.form.parent = undefined;
  quick.form.remark = '';
  quick.form.term = undefined;
  quick.form.startDate = undefined;
  quick.form.endDate = undefined;
  quick.form.course = undefined;
  quick.form.day = undefined;
  quick.form.time = undefined;
  quick.form.thing = undefined;
  quick.results = [];
  quick.selectedSlot = null;
  quick.searched = false;
};

const loadQuickOptions = async () => {
  const requests: Promise<any>[] = [listTermApi({}), listThingApi({}), listCourseCatalogApi({}), listTimeApi({})];
  if (!quick.parentData.length) {
    requests.push(listUserApi({}));
  }

  try {
    const [termResponse, thingResponse, courseResponse, timeResponse, parentResponse] = await Promise.all(requests);
    quick.terms = termResponse?.data || [];
    quick.things = thingResponse?.data || [];
    quick.courses = courseResponse?.data || [];
    quick.times = timeResponse?.data || [];
    if (parentResponse) {
      quick.parentData = (parentResponse.data || [])
        .filter((item: any) => item.role === '1')
        .map((item: any) => ({
          value: item.id,
          label: `${item.nickname || item.username} · @${item.username} · ID ${item.id}${item.mobile ? ` · ${item.mobile}` : ''}`,
        }));
    }
  } catch (err: any) {
    message.error(err.msg || 'Failed to load class options');
  }
};

const openQuickAdd = async () => {
  if (!canManageStudents.value) {
    return;
  }
  resetQuickForm();
  quick.visible = true;
  await loadQuickOptions();
};

const closeQuickAdd = () => {
  if (quick.saving) {
    return;
  }
  quick.visible = false;
};

const clearQuickResults = () => {
  quick.results = [];
  quick.selectedSlot = null;
  quick.form.thing = undefined;
  quick.searched = false;
};

const selectedQuickTerm = computed(() => (
  quick.terms.find((term: any) => Number(term.id) === Number(quick.form.term))
));

const handleQuickTermChange = () => {
  const term = selectedQuickTerm.value;
  quick.form.startDate = term?.expect_time ? dayjs(term.expect_time).format('YYYY-MM-DD') : undefined;
  quick.form.endDate = term?.return_time ? dayjs(term.return_time).format('YYYY-MM-DD') : undefined;
  clearQuickResults();
};

const outsideQuickTerm = (current: Dayjs) => {
  const term = selectedQuickTerm.value;
  if (!term?.expect_time || !term?.return_time) return false;
  return current.isBefore(dayjs(term.expect_time), 'day') || current.isAfter(dayjs(term.return_time), 'day');
};

const disableQuickStartDate = (current: Dayjs) => (
  outsideQuickTerm(current)
  || Boolean(quick.form.endDate && current.isAfter(dayjs(quick.form.endDate), 'day'))
);

const disableQuickEndDate = (current: Dayjs) => (
  outsideQuickTerm(current)
  || Boolean(quick.form.startDate && current.isBefore(dayjs(quick.form.startDate), 'day'))
);

const handleQuickCourseChange = () => {
  quick.form.day = undefined;
  quick.form.time = undefined;
  clearQuickResults();
};

const findAvailableSlots = async () => {
  if (!quick.form.term || !quick.form.startDate || !quick.form.endDate || !quick.form.course) {
    message.warning('Please select the term, class dates, and course first');
    return;
  }

  quick.searching = true;
  quick.searched = false;
  quick.selectedSlot = null;
  try {
    const response = await availableSlotsApi({
      term: quick.form.term,
      start_date: quick.form.startDate,
      end_date: quick.form.endDate,
      course: quick.form.course,
      day: quick.form.day,
      time: quick.form.time,
    });
    quick.results = response.data || [];
    quick.searched = true;
    await nextTick();
    quickResultsSection.value?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
    if (!quick.results.length) {
      message.info('No matching class found');
    }
  } catch (err: any) {
    message.error(err.msg || 'Failed to find available slots');
  } finally {
    quick.searching = false;
  }
};

const isQuickSlotAvailable = (slot: any) => (
  slot.available_seats === null
  || slot.available_seats === undefined
  || Number(slot.available_seats) > 0
);

const selectQuickSlot = (slot: any) => {
  if (!isQuickSlotAvailable(slot)) {
    return;
  }
  quick.selectedSlot = slot;
  quick.form.thing = slot.id;
};

const saveQuickStudent = async () => {
  if (!quick.form.name.trim()) {
    message.warning('Please enter student name');
    return;
  }
  if (!quick.form.term || !quick.form.startDate || !quick.form.endDate || !quick.selectedSlot) {
    message.warning('Please select an available class');
    return;
  }

  const formData = new FormData();
  formData.append('name', quick.form.name.trim());
  formData.append('term', String(quick.form.term));
  formData.append('start_date', quick.form.startDate);
  formData.append('end_date', quick.form.endDate);
  if (quick.selectedSlot.id) {
    formData.append('thing', String(quick.selectedSlot.id));
  } else {
    formData.append('course', quick.selectedSlot.title);
    formData.append('room', String(quick.selectedSlot.room_id));
    formData.append('day', quick.selectedSlot.day);
    formData.append('time', String(quick.selectedSlot.time_id));
  }
  if (quick.form.age !== undefined && quick.form.age !== null) formData.append('age', String(quick.form.age));
  if (quick.form.gender) formData.append('gender', quick.form.gender);
  if (quick.form.parent) formData.append('parent', String(quick.form.parent));
  if (quick.form.remark.trim()) formData.append('remark', quick.form.remark.trim());

  quick.saving = true;
  try {
    const response = await quickCreateApi(formData);
    notifyScheduleDataChanged();
    message.success(response.msg || 'Student and class created');
    quick.visible = false;
    getDataList();
  } catch (err: any) {
    message.error(err.msg || 'Failed to create student and class');
  } finally {
    quick.saving = false;
  }
};

const resetCourseAdd = () => {
  courseAdd.searching = false;
  courseAdd.saving = false;
  courseAdd.searched = false;
  courseAdd.results = [];
  courseAdd.selectedSlot = null;
  courseAdd.form.term = undefined;
  courseAdd.form.startDate = undefined;
  courseAdd.form.endDate = undefined;
  courseAdd.form.course = undefined;
  courseAdd.form.day = undefined;
  courseAdd.form.time = undefined;
};

const openCourseAdd = async (student: any) => {
  if (!canManageStudents.value || !student?.id) return;
  resetCourseAdd();
  courseAdd.studentId = Number(student.id);
  courseAdd.studentName = student.name || `Student #${student.id}`;
  detail.visible = false;
  courseAdd.visible = true;
  await loadQuickOptions();
};

const closeCourseAdd = () => {
  if (courseAdd.saving) return;
  courseAdd.visible = false;
  if (courseAdd.studentId) loadStudentDetail(courseAdd.studentId);
};

const clearCourseAddResults = () => {
  courseAdd.results = [];
  courseAdd.selectedSlot = null;
  courseAdd.searched = false;
};

const selectedCourseAddTerm = computed(() => (
  quick.terms.find((term: any) => Number(term.id) === Number(courseAdd.form.term))
));

const handleCourseAddTermChange = () => {
  const term = selectedCourseAddTerm.value;
  courseAdd.form.startDate = term?.expect_time ? dayjs(term.expect_time).format('YYYY-MM-DD') : undefined;
  courseAdd.form.endDate = term?.return_time ? dayjs(term.return_time).format('YYYY-MM-DD') : undefined;
  clearCourseAddResults();
};

const outsideCourseAddTerm = (current: Dayjs) => {
  const term = selectedCourseAddTerm.value;
  if (!term?.expect_time || !term?.return_time) return false;
  return current.isBefore(dayjs(term.expect_time), 'day') || current.isAfter(dayjs(term.return_time), 'day');
};

const disableCourseAddStartDate = (current: Dayjs) => (
  outsideCourseAddTerm(current)
  || Boolean(courseAdd.form.endDate && current.isAfter(dayjs(courseAdd.form.endDate), 'day'))
);

const disableCourseAddEndDate = (current: Dayjs) => (
  outsideCourseAddTerm(current)
  || Boolean(courseAdd.form.startDate && current.isBefore(dayjs(courseAdd.form.startDate), 'day'))
);

const handleCourseAddCourseChange = () => {
  courseAdd.form.day = undefined;
  courseAdd.form.time = undefined;
  clearCourseAddResults();
};

const findCourseAddSlots = async () => {
  if (!courseAdd.studentId || !courseAdd.form.term || !courseAdd.form.startDate
    || !courseAdd.form.endDate || !courseAdd.form.course || !courseAdd.form.day) {
    message.warning('Please select the term, class dates, course, and day first');
    return;
  }
  courseAdd.searching = true;
  courseAdd.searched = false;
  courseAdd.selectedSlot = null;
  try {
    const response = await availableSlotsApi({
      student: courseAdd.studentId,
      term: courseAdd.form.term,
      start_date: courseAdd.form.startDate,
      end_date: courseAdd.form.endDate,
      course: courseAdd.form.course,
      day: courseAdd.form.day,
      time: courseAdd.form.time,
    });
    courseAdd.results = response.data || [];
    courseAdd.searched = true;
    if (!courseAdd.results.length) message.info('No matching class found');
  } catch (err: any) {
    message.error(err.msg || 'Failed to find available slots');
  } finally {
    courseAdd.searching = false;
  }
};

const isCourseAddSlotAvailable = (slot: any) => (
  !slot.conflict
  && (slot.available_seats === null
    || slot.available_seats === undefined
    || Number(slot.available_seats) > 0)
);

const selectCourseAddSlot = (slot: any) => {
  if (!isCourseAddSlotAvailable(slot)) return;
  courseAdd.selectedSlot = slot;
};

const saveCourseAdd = async () => {
  if (!courseAdd.studentId || !courseAdd.form.term || !courseAdd.form.startDate
    || !courseAdd.form.endDate || !courseAdd.selectedSlot) {
    message.warning('Please select an available class');
    return;
  }
  const formData = new FormData();
  formData.append('student', String(courseAdd.studentId));
  formData.append('term', String(courseAdd.form.term));
  formData.append('start_date', courseAdd.form.startDate);
  formData.append('end_date', courseAdd.form.endDate);
  if (courseAdd.selectedSlot.id) {
    formData.append('thing', String(courseAdd.selectedSlot.id));
  } else {
    formData.append('course', courseAdd.selectedSlot.title);
    formData.append('room', String(courseAdd.selectedSlot.room_id));
    formData.append('day', courseAdd.selectedSlot.day);
    formData.append('time', String(courseAdd.selectedSlot.time_id));
  }

  courseAdd.saving = true;
  try {
    const response = await addCourseApi(formData);
    if (response.code !== 0) throw new Error(response.msg || 'Failed to add course');
    notifyScheduleDataChanged();
    message.success('Course added to existing student');
    const studentId = courseAdd.studentId;
    courseAdd.visible = false;
    getDataList();
    await loadStudentDetail(studentId);
  } catch (err: any) {
    message.error(err?.message || err?.msg || 'Failed to add course');
  } finally {
    courseAdd.saving = false;
  }
};

const handleEdit = (record: any) => {
  if (!canManageStudents.value) {
    return;
  }
  if (!modal.parentData.length) {
    getParentDataList();
  }
  resetForm();
  modal.visible = true;
  modal.editFlag = true;
  modal.title = 'Edit Student';
  for (const key in modal.form) {
    modal.form[key] = record[key];
  }
};

const loadStudentDetail = async (studentId: number) => {
  detail.visible = true;
  detail.loading = true;
  commentsExpanded.value = false;
  void loadTrialTeacherOptions();
  try {
    const res = await detailApi({ id: studentId });
    detail.record = res.data || {};
  } catch (err: any) {
    message.error(err.msg || 'Failed to load student detail');
    detail.visible = false;
  } finally {
    detail.loading = false;
  }
};

const saveTrialTeacher = async (course: any) => {
  if (!course.session_id) return;
  trialTeacherSavingId.value = course.session_id;
  try {
    const teacherName = String(course.teacher_name || '').trim();
    const response = await updateTeacherApi(course.session_id, teacherName);
    if (response.code !== 0) throw new Error(response.msg || 'Failed to save trial teacher');
    course.teacher_name = response.data.teacher_name;
    course.bonus_status = response.data.bonus_status;
    message.success(course.teacher_name ? 'Trial teacher saved' : 'Trial teacher cleared');
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Failed to save trial teacher');
  } finally {
    trialTeacherSavingId.value = null;
  }
};

const openCourseEnd = (course: any) => {
  const today = dayjs().format('YYYY-MM-DD');
  courseEnd.orderId = course.order_id;
  courseEnd.className = course.class_name || 'Course';
  courseEnd.startDate = course.start_date;
  courseEnd.currentEndDate = course.end_date;
  courseEnd.endDate = dayjs(today).isAfter(dayjs(course.end_date), 'day')
    ? course.end_date
    : dayjs(today).isBefore(dayjs(course.start_date), 'day')
      ? course.start_date
      : today;
  courseEnd.visible = true;
};

const closeCourseEnd = () => {
  courseEnd.visible = false;
  courseEnd.saving = false;
};

const disableCourseEndDate = (current: Dayjs) => (
  Boolean(courseEnd.startDate && current.isBefore(dayjs(courseEnd.startDate), 'day'))
  || Boolean(courseEnd.currentEndDate && current.isAfter(dayjs(courseEnd.currentEndDate), 'day'))
);

const saveCourseEnd = async () => {
  if (!courseEnd.orderId || !courseEnd.endDate || !detail.record.id) return;
  courseEnd.saving = true;
  try {
    const response = await endCourseApi({
      student_id: detail.record.id,
      order_id: courseEnd.orderId,
      end_date: courseEnd.endDate,
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not end course');
    notifyScheduleDataChanged();
    message.success(response.msg || 'Course ended');
    courseEnd.visible = false;
    await loadStudentDetail(detail.record.id);
    await getDataList();
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not end course');
  } finally {
    courseEnd.saving = false;
  }
};

const courseStatusColor = (status: string) => {
  if (status === 'Finished') return 'default';
  if (status === 'Ends today') return 'orange';
  if (status === 'Frozen') return 'blue';
  return 'green';
};

const freezeStatusColor = (status: string) => {
  if (status === 'Frozen') return 'blue';
  if (status === 'Scheduled') return 'purple';
  if (status === 'Completed') return 'green';
  return 'default';
};

const openCourseFreeze = (course: any, freeze?: any) => {
  const today = dayjs();
  const defaultStart = dayjs(course.start_date).isAfter(today, 'day')
    ? dayjs(course.start_date)
    : today;
  let defaultResume = defaultStart.add(7, 'day');
  if (course.end_date && defaultResume.isAfter(dayjs(course.end_date), 'day')) {
    defaultResume = dayjs(course.end_date);
  }
  courseFreeze.freezeId = freeze?.id;
  courseFreeze.orderId = course.order_id;
  courseFreeze.className = course.class_name || 'Course';
  courseFreeze.courseStartDate = course.start_date;
  courseFreeze.courseEndDate = course.end_date;
  courseFreeze.startDate = freeze?.start_date || defaultStart.format('YYYY-MM-DD');
  courseFreeze.resumeDate = freeze?.resume_date || defaultResume.format('YYYY-MM-DD');
  courseFreeze.reason = freeze?.reason || '';
  courseFreeze.visible = true;
};

const closeCourseFreeze = () => {
  courseFreeze.visible = false;
  courseFreeze.saving = false;
};

const disableCourseFreezeStartDate = (current: Dayjs) => (
  Boolean(courseFreeze.courseStartDate && current.isBefore(dayjs(courseFreeze.courseStartDate), 'day'))
  || Boolean(courseFreeze.courseEndDate && !current.isBefore(dayjs(courseFreeze.courseEndDate), 'day'))
);

const disableCourseFreezeResumeDate = (current: Dayjs) => (
  Boolean(courseFreeze.startDate && !current.isAfter(dayjs(courseFreeze.startDate), 'day'))
  || Boolean(courseFreeze.courseEndDate && current.isAfter(dayjs(courseFreeze.courseEndDate), 'day'))
);

const saveCourseFreeze = async () => {
  if (!courseFreeze.orderId || !courseFreeze.startDate || !courseFreeze.resumeDate || !detail.record.id) return;
  courseFreeze.saving = true;
  try {
    const response = await freezeCourseApi({
      freeze_id: courseFreeze.freezeId,
      student_id: detail.record.id,
      order_id: courseFreeze.orderId,
      start_date: courseFreeze.startDate,
      resume_date: courseFreeze.resumeDate,
      reason: courseFreeze.reason,
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not save course freeze');
    notifyScheduleDataChanged();
    message.success(response.msg || 'Course freeze saved');
    courseFreeze.visible = false;
    await loadStudentDetail(detail.record.id);
    await getDataList();
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not save course freeze');
  } finally {
    courseFreeze.saving = false;
  }
};

const finishCourseFreeze = async (freeze: any) => {
  if (!freeze?.id || !detail.record.id) return;
  try {
    const response = await resumeCourseApi({
      freeze_id: freeze.id,
      student_id: detail.record.id,
    });
    if (response.code !== 0) throw new Error(response.msg || 'Could not update course freeze');
    notifyScheduleDataChanged();
    message.success(response.msg || 'Course freeze updated');
    await loadStudentDetail(detail.record.id);
    await getDataList();
  } catch (error: any) {
    message.error(error?.message || error?.msg || 'Could not update course freeze');
  }
};

const openImportComments = () => {
  if (!canManageStudents.value) {
    return;
  }
  importModal.visible = true;
  importModal.result = null;
};

const closeImportComments = () => {
  importModal.visible = false;
};

const beforeImportFileUpload = (file: any) => {
  const fileName = String(file?.name || '').toLowerCase();
  if (!['.xlsx', '.xlsm', '.csv'].some((extension) => fileName.endsWith(extension))) {
    message.warning('Please select an Excel or CSV file');
    return false;
  }
  importModal.file = file;
  importModal.fileList = [file];
  importModal.result = null;
  return false;
};

const removeImportFile = () => {
  importModal.file = null;
  importModal.fileList = [];
};

const submitImportComments = async () => {
  if (!canManageStudents.value) {
    return;
  }
  const text = importModal.text.trim();
  if (!importModal.file && !text) {
    message.warning('Please select an Excel / CSV file or paste CSV content');
    return;
  }
  const formData = new FormData();
  if (importModal.file) {
    formData.append('file', importModal.file);
  }
  if (text) {
    formData.append('text', text);
  }
  importModal.loading = true;
  try {
    const res = await importCommentsApi(formData);
    importModal.result = res.data;
    notifyScheduleDataChanged();
    message.success(res.msg || 'Comments imported');
    if (!importModal.result?.error_count) {
      importModal.visible = false;
      importModal.text = '';
      removeImportFile();
    }
    if (detail.visible && detail.record.id) {
      loadStudentDetail(detail.record.id);
    }
  } catch (err: any) {
    message.error(err.msg || 'Failed to import comments');
  } finally {
    importModal.loading = false;
  }
};

const handleView = (record: any) => {
  router.push({
    name: 'student',
    query: { id: record.id },
  });
};

const closeDetail = () => {
  detail.visible = false;
  const returnTo = String(route.query.returnTo || '');
  if (returnTo.startsWith('/admin/schedule') || returnTo.startsWith('/admin/classroom')) {
    router.push(returnTo);
    return;
  }
  router.push({ name: 'student' });
};

const confirmDelete = (record: any) => {
  if (!canManageStudents.value) {
    return;
  }
  deleteApi({ ids: record.id })
    .then(() => {
      notifyScheduleDataChanged();
      getDataList();
    })
    .catch((err) => {
      message.error(err.msg || 'Operation Failed');
    });
};

const handleBatchDelete = () => {
  if (!canManageStudents.value) {
    return;
  }
  if (data.selectedRowKeys.length <= 0) {
    message.warn('Select items to delete');
    return;
  }

  deleteApi({ ids: data.selectedRowKeys.join(',') })
    .then(() => {
      message.success('Delete Successful');
      notifyScheduleDataChanged();
      data.selectedRowKeys = [];
      getDataList();
    })
    .catch((err) => {
      message.error(err.msg || 'Operation Failed');
    });
};

const handleOk = () => {
  if (!canManageStudents.value) {
    return;
  }
  myform.value
    ?.validate()
    .then(() => {
      const formData = new FormData();
      formData.append('name', modal.form.name || '');
      if (modal.form.age !== undefined && modal.form.age !== null) {
        formData.append('age', String(modal.form.age));
      }
      if (modal.form.gender) {
        formData.append('gender', modal.form.gender);
      }
      if (modal.form.parent !== undefined && modal.form.parent !== null && modal.form.parent !== '') {
        formData.append('parent', String(modal.form.parent));
      }
      if (modal.form.remark) {
        formData.append('remark', modal.form.remark);
      }

      const action = modal.editFlag ? updateApi({ id: modal.form.id }, formData) : createApi(formData);
      action
        .then(() => {
          notifyScheduleDataChanged();
          hideModal();
          getDataList();
        })
        .catch((err) => {
          message.error(err.msg || 'Operation Failed');
        });
    })
    .catch(() => {});
};

const handleCancel = () => {
  hideModal();
};

const hideModal = () => {
  modal.visible = false;
};
</script>

<style scoped lang="less">
.parent-identity {
  display: grid;
  gap: 2px;
  min-width: 0;
}

.parent-identity strong {
  color: #152844;
}

.parent-identity span {
  color: #64748b;
  font-size: 12px;
}

.page-view {
  min-height: 100%;
  background: #fff;
  padding: 24px;
  display: flex;
  flex-direction: column;
}

.table-operations {
  margin-bottom: 16px;
  text-align: right;
}

.quick-help {
  margin-bottom: 16px;
}

.course-add-notice {
  margin-bottom: 18px;
}

.quick-filter-grid {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
}

.quick-results {
  margin-top: 0;
}

.quick-search-results {
  margin-top: 18px;
  scroll-margin-bottom: 88px;
}

.quick-results-title {
  color: #334155;
  font-size: 13px;
  font-weight: 600;
  margin-bottom: 8px;
}

.quick-slot {
  align-items: center;
  background: #f8fbff;
  border: 1px solid #b8d4f5;
  border-radius: 4px;
  color: #17365d;
  cursor: pointer;
  display: flex;
  gap: 12px;
  justify-content: space-between;
  margin-bottom: 8px;
  padding: 10px 12px;
  text-align: left;
  width: 100%;
}

.quick-slot:hover,
.quick-slot.selected {
  background: #eaf3ff;
  border-color: #1677ff;
}

.quick-slot.full {
  background: #fafafa;
  border-color: #d9d9d9;
  color: #8c8c8c;
  cursor: not-allowed;
}

.quick-slot-main {
  display: grid;
  gap: 3px;
  min-width: 0;
}

.quick-slot-main span {
  color: #64748b;
  font-size: 12px;
}

.quick-slot-main .course-add-conflict {
  color: #cf1322;
  font-size: 11px;
}

.quick-slot-capacity {
  flex: 0 0 auto;
  font-weight: 600;
  text-align: right;
}

.quick-slot-capacity small {
  color: #16a34a;
  display: block;
  font-size: 11px;
  font-weight: 400;
  margin-top: 2px;
}

.quick-slot.full .quick-slot-capacity small {
  color: #dc2626;
}

.quick-drawer-footer {
  display: flex;
  gap: 8px;
  justify-content: flex-end;
}

.class-list {
  display: flex;
  flex-direction: column;
  gap: 4px;
  text-align: left;
  line-height: 20px;
  min-width: 360px;
}

.detail-view {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.detail-actions {
  display: flex;
  justify-content: flex-end;
}

.detail-row {
  display: grid;
  grid-template-columns: 120px 1fr;
  gap: 12px;
  line-height: 22px;
}

.detail-row-block {
  align-items: start;
}

.detail-label {
  color: #64748b;
  font-weight: 600;
}

.course-history {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.trial-package-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.trial-report-summary {
  display: grid;
  grid-template-columns: repeat(6, minmax(110px, 1fr));
  border: 1px solid #d9d9d9;
  margin-bottom: 8px;
}

.trial-report-summary > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-height: 72px;
  padding: 12px 14px;
  border-right: 1px solid #e8e8e8;
}

.trial-report-summary > div:last-child {
  border-right: 0;
}

.trial-report-summary span,
.trial-rate-note {
  color: #64748b;
}

.trial-report-summary strong {
  font-size: 24px;
  line-height: 28px;
}

.trial-report-summary .trial-rate strong {
  color: #1677ff;
}

.trial-rate-note {
  margin-bottom: 16px;
  font-size: 13px;
}

.trial-report-session {
  align-items: center;
  display: grid;
  gap: 4px 8px;
  grid-template-columns: minmax(220px, 1fr) auto;
  line-height: 20px;
  padding: 2px 0;
}

.expiry-report-toolbar {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 12px 24px;
  margin-bottom: 16px;
}

.expiry-report-toolbar > div {
  align-items: center;
  display: flex;
  gap: 8px;
}

.expiry-report-date,
.expiry-parent-account {
  color: #64748b;
}

.expiry-report-date {
  margin-left: auto;
}

.expiry-report-summary {
  display: grid;
  grid-template-columns: repeat(4, minmax(140px, 1fr));
  border: 1px solid #d9d9d9;
  margin-bottom: 20px;
}

.expiry-report-summary > div {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-height: 72px;
  padding: 12px 14px;
  border-right: 1px solid #e8e8e8;
}

.expiry-report-summary > div:last-child {
  border-right: 0;
}

.expiry-report-summary span {
  color: #64748b;
}

.expiry-report-summary strong {
  font-size: 24px;
  line-height: 28px;
}

.expiry-report-summary .expiry-report-nearest {
  color: #d46b08;
  font-size: 18px;
}

.expiry-report-heading {
  font-size: 16px;
  margin: 18px 0 10px;
}

.teacher-renewal-summary {
  border: 1px solid #d9d9d9;
  display: grid;
  grid-template-columns: repeat(8, minmax(115px, 1fr));
  margin-bottom: 20px;
}

.teacher-report-note {
  margin-bottom: 16px;
}

.teacher-renewal-summary > div {
  border-right: 1px solid #e8e8e8;
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-height: 72px;
  padding: 12px 14px;
}

.teacher-renewal-summary > div:last-child {
  border-right: 0;
}

.teacher-renewal-summary span {
  color: #64748b;
}

.teacher-renewal-summary strong {
  font-size: 22px;
  line-height: 28px;
}

.teacher-renewal-summary .renewed-number {
  color: #389e0d;
}

.teacher-renewal-summary .planned-number {
  color: #1677ff;
}

.teacher-renewal-summary .follow-up-number {
  color: #d46b08;
}

.teacher-renewal-detail-heading {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 12px;
  justify-content: space-between;
}

.renewal-plan-detail {
  color: #64748b;
  font-size: 12px;
  line-height: 18px;
  margin-top: 3px;
}

.expiry-parent-account {
  font-size: 12px;
  margin-top: 2px;
}

@media (max-width: 760px) {
  .expiry-report-date {
    margin-left: 0;
    width: 100%;
  }

  .expiry-report-summary {
    grid-template-columns: repeat(2, minmax(120px, 1fr));
  }

  .teacher-renewal-summary {
    grid-template-columns: repeat(2, minmax(120px, 1fr));
  }

  .expiry-report-summary > div:nth-child(2n) {
    border-right: 0;
  }
}

@media (max-width: 900px) {
  .trial-report-summary {
    grid-template-columns: repeat(2, minmax(120px, 1fr));
  }

  .trial-report-summary > div:nth-child(2n) {
    border-right: 0;
  }
}

.trial-package-item {
  border: 1px solid #d8c7ff;
  border-left: 4px solid #722ed1;
  border-radius: 4px;
  background: #fbf9ff;
  padding: 10px 12px;
}

.trial-package-head {
  align-items: center;
  display: flex;
  justify-content: space-between;
  margin-bottom: 8px;
}

.trial-package-statuses {
  display: flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
}

.trial-course-list {
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.trial-course-row {
  color: #334155;
  display: flex;
  flex-direction: column;
  gap: 10px;
  line-height: 20px;
  padding: 6px 0;
}

.trial-course-main {
  display: grid;
  gap: 10px;
  grid-template-columns: 78px minmax(0, 1fr);
}

.trial-session-teacher {
  align-items: center;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  padding-left: 88px;
}

.trial-course-missing {
  color: #b45309;
}

.course-history-item {
  border: 1px solid #e5e7eb;
  border-radius: 4px;
  padding: 10px 12px;
}

.course-history-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}

.course-history-meta {
  color: #475569;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 14px;
  line-height: 20px;
}

.course-freeze-history {
  border-top: 1px solid #dbeafe;
  display: flex;
  flex-direction: column;
  gap: 6px;
  margin-top: 10px;
  padding-top: 8px;
}

.course-freeze-history-item {
  align-items: center;
  color: #334155;
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  line-height: 22px;
}

.course-freeze-reason {
  color: #64748b;
  flex-basis: 100%;
  padding-left: 4px;
}

.absence-history {
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.absence-history-item {
  border: 1px solid #ffd8bf;
  border-radius: 4px;
  background: #fffaf5;
  padding: 10px 12px;
}

.absence-history-main {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 6px;
}

.course-history-actions {
  align-items: center;
  display: flex;
  gap: 4px;
}

.absence-date {
  color: #b45309;
  font-weight: 600;
  margin-left: 10px;
}

.absence-history-meta {
  color: #475569;
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 4px 14px;
  line-height: 20px;
}

.absence-reason {
  color: #7c2d12;
  margin: 8px 0 0;
  white-space: pre-wrap;
}

.comment-history {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.comment-history-item {
  border-left: 3px solid #84adff;
  background: #f8fafc;
  padding: 9px 11px;
}

.comment-meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  color: #64748b;
  font-size: 12px;
}

.comment-history-item p {
  margin: 5px 0 0;
  color: #1e293b;
  line-height: 20px;
  white-space: pre-wrap;
}

.comment-toggle {
  align-self: flex-start;
  padding-left: 0;
}

.import-help {
  color: #475569;
  line-height: 22px;
  margin-bottom: 10px;
}

.import-help code {
  background: #f1f5f9;
  border-radius: 4px;
  color: #0f172a;
  display: block;
  margin-top: 6px;
  padding: 3px 6px;
}

.import-result {
  color: #166534;
  margin-top: 10px;
}

.import-fallback-label {
  color: #64748b;
  font-size: 12px;
  margin: 12px 0 6px;
}

.import-errors {
  background: #fff7ed;
  border: 1px solid #fed7aa;
  color: #9a3412;
  margin-top: 10px;
  padding: 8px 10px;
}

.trial-booking-session {
  border: 1px solid #d7e2ef;
  border-radius: 6px;
  padding: 12px 14px 0;
  margin-bottom: 12px;
}

.trial-booking-fields {
  display: grid;
  grid-template-columns: 1fr 1fr;
  gap: 12px;
  margin-top: 12px;
}

.trial-session-fields {
  grid-template-columns: repeat(3, minmax(0, 1fr));
}

.trial-empty-help {
  color: #b45309;
  font-size: 12px;
  margin-top: 6px;
}

.trial-teacher-warning {
  margin-top: 8px;
  padding: 8px 10px;
  border-left: 3px solid #d99b2b;
  background: #fff8e8;
  color: #76510d;
  font-size: 13px;
}

@media (max-width: 640px) {
  .trial-booking-fields,
  .trial-session-fields {
    grid-template-columns: 1fr;
    gap: 0;
  }
  .quick-filter-grid {
    grid-template-columns: 1fr;
    gap: 0;
  }
}
</style>
