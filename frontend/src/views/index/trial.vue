<template>
  <div class="trial-page">
    <Header />
    <main class="trial-content">
      <header class="page-head">
        <div><span class="eyebrow">TRIAL BOOKING</span><h1>Choose a trial package</h1><p>Available classes and seats come directly from the school schedule.</p></div>
        <button class="back-btn" @click="router.back()">Back</button>
      </header>
      <section class="setup-row">
        <label><span>Student</span><select v-model="form.childId" @change="resetOptions"><option value="">Select student</option><option v-for="child in children" :key="child.id" :value="child.id">{{ child.name }}</option></select></label>
        <label><span>Trial package</span><select v-model="form.packageType" @change="selectTemplate"><option v-for="item in templates" :key="item.key" :value="item.key">{{ item.label }}</option></select></label>
      </section>
      <section v-if="currentTemplate" class="package-summary"><strong>{{ currentTemplate.label }}</strong><span>{{ currentTemplate.sessions.length }} sessions</span></section>
      <section class="session-list">
        <article v-for="(session, index) in form.sessions" :key="index" class="session-card">
          <header><div><span>SESSION {{ index + 1 }}</span><h2>{{ session.label }} · {{ session.duration }} minutes</h2></div><b v-if="session.option">{{ session.option.remaining }} seats left</b></header>
          <div class="session-fields">
            <label><span>Subject</span><select v-model="session.subject" :disabled="session.subjectLocked" @change="clearOption(index)"><option v-for="subject in subjects" :key="subject" :value="subject">{{ subject }}</option></select></label>
            <label><span>Date</span><input v-model="session.date" type="date" :min="today" @change="loadOptions(index)" /></label>
          </div>
          <label class="class-field"><span>Class, time and room</span><select v-model="session.optionKey" :disabled="!session.date || session.loading" @change="chooseOption(index)"><option value="">{{ session.loading ? 'Loading available classes...' : 'Select an available class' }}</option><option v-for="option in session.options" :key="option.option_key" :value="option.option_key">{{ option.course }} · {{ option.start }}-{{ option.end }} · {{ option.room }} · {{ option.remaining }} seats left</option></select></label>
          <p v-if="session.date && !session.loading && session.options.length === 0" class="empty-state">No available classes for this date and subject.</p>
        </article>
      </section>
      <label class="note-field"><span>Note (optional)</span><textarea v-model="form.note" rows="3" placeholder="Anything the school should know"></textarea></label>
      <button class="submit-btn" :disabled="submitting || !canSubmit" @click="submitPackage">{{ submitting ? 'Submitting...' : 'Submit trial package' }}</button>
    </main>
    <Footer />
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue';
import { message } from 'ant-design-vue';
import Header from '/@/views/index/components/header.vue';
import Footer from '/@/views/index/components/footer.vue';
import { listApi as listChildApi } from '/@/api/index/child';
import { createTrialPackageApi, listTrialOptionsApi, listTrialTemplatesApi } from '/@/api/index/trial';
import { useUserStore } from '/@/store';

const router = useRouter();
const userStore = useUserStore();
const subjects = ['Robotics', 'Coding', 'AI', '3D', 'VEX IQ', 'VEX V5', 'Spark Maths', 'Tech Innovator'];
const today = new Date().toISOString().slice(0, 10);
const children = ref<any[]>([]);
const templates = ref<any[]>([]);
const submitting = ref(false);
const form = reactive<any>({ childId: '', packageType: '', sessions: [], note: '' });
const currentTemplate = computed(() => templates.value.find((item) => item.key === form.packageType));
const canSubmit = computed(() => Boolean(form.childId && form.packageType && form.sessions.length && form.sessions.every((session) => session.date && session.option)));

onMounted(async () => {
  if (!userStore.user_id) { message.warn('Please log in before booking a trial'); router.push({ name: 'login', query: { redirect: '/index/trial' } }); return; }
  try {
    const [childResult, templateResult] = await Promise.all([listChildApi({ parent: userStore.user_id }), listTrialTemplatesApi()]);
    children.value = childResult.data || [];
    templates.value = templateResult.data || [];
    if (children.value.length === 1) form.childId = children.value[0].id;
    if (templates.value.length) { form.packageType = templates.value[0].key; selectTemplate(); }
  } catch (error: any) { message.error(error?.msg || 'Failed to load trial booking data'); }
});

const selectTemplate = () => {
  form.sessions = (currentTemplate.value?.sessions || []).map((session) => ({ label: session.label, subject: session.subject, course: session.course || '', duration: session.duration, startInterval: session.start_interval || 30, subjectLocked: Boolean(session.subject_locked), date: '', optionKey: '', option: null, options: [], loading: false }));
};
const resetOptions = () => form.sessions.forEach((_, index) => clearOption(index));
const clearOption = (index) => { const session = form.sessions[index]; session.optionKey = ''; session.option = null; session.options = []; if (session.date && form.childId) loadOptions(index); };
const loadOptions = async (index) => {
  const session = form.sessions[index]; session.optionKey = ''; session.option = null; session.options = [];
  if (!form.childId || !session.date) return;
  session.loading = true;
  try { const result = await listTrialOptionsApi({ child_id: form.childId, date: session.date, subject: session.subject, course: session.course, duration: session.duration, start_interval: session.startInterval }); session.options = result.data || []; }
  catch (error: any) { message.error(error?.msg || 'Failed to load available classes'); }
  finally { session.loading = false; }
};
const chooseOption = (index) => { const session = form.sessions[index]; session.option = session.options.find((item) => item.option_key === session.optionKey) || null; };
const submitPackage = async () => {
  if (!canSubmit.value) return;
  submitting.value = true;
  try {
    await createTrialPackageApi({ child_id: form.childId, package_type: form.packageType, parent_note: form.note, sessions: form.sessions.map((session) => ({ subject: session.subject, date: session.date, lesson_id: session.option.lesson_id, start: session.option.start })) });
    message.success('Trial package submitted'); router.push({ name: 'mobile' });
  } catch (error: any) { message.error(error?.msg || 'Failed to submit trial package'); }
  finally { submitting.value = false; }
};
</script>

<style scoped lang="less">
.trial-page { min-height: 100vh; background: #f5f7fb; color: #172033; }
.trial-content { width: min(980px, calc(100% - 32px)); margin: 0 auto; padding: 32px 0 64px; }
.page-head { display: flex; justify-content: space-between; gap: 24px; align-items: flex-start; margin-bottom: 24px; }
.page-head h1 { margin: 4px 0 8px; font-size: 34px; letter-spacing: 0; }.page-head p { margin: 0; color: #64748b; }.eyebrow { color: #2563eb; font-weight: 700; font-size: 12px; }
.back-btn,.submit-btn { border: 0; cursor: pointer; }.back-btn { background: #fff; border: 1px solid #d7deea; padding: 10px 18px; }
.setup-row { display: grid; grid-template-columns: 1fr 1.4fr; gap: 16px; margin-bottom: 16px; }label span { display: block; margin-bottom: 7px; color: #475569; font-size: 13px; font-weight: 700; }
select,input,textarea { width: 100%; box-sizing: border-box; border: 1px solid #cbd5e1; background: #fff; padding: 11px 12px; color: #172033; font: inherit; }select:focus,input:focus,textarea:focus { outline: 2px solid #93c5fd; border-color: #2563eb; }
.package-summary { display: flex; justify-content: space-between; padding: 14px 16px; background: #e8f1ff; border-left: 4px solid #2563eb; margin-bottom: 16px; }.session-list { display: grid; gap: 14px; }
.session-card { background: #fff; border: 1px solid #dce3ed; padding: 18px; }.session-card header { display: flex; justify-content: space-between; gap: 12px; margin-bottom: 16px; }.session-card header span { color: #2563eb; font-size: 11px; font-weight: 800; }.session-card h2 { margin: 4px 0 0; font-size: 18px; letter-spacing: 0; }.session-card header b { color: #15803d; white-space: nowrap; }
.session-fields { display: grid; grid-template-columns: 1fr 1fr; gap: 14px; }.class-field { display: block; margin-top: 14px; }.empty-state { color: #b45309; margin: 10px 0 0; }.note-field { display: block; margin-top: 18px; }
.submit-btn { width: 100%; margin-top: 18px; padding: 14px; background: #1677ff; color: #fff; font-weight: 700; }.submit-btn:disabled { background: #aeb9c8; cursor: not-allowed; }
@media (max-width:680px) { .trial-content { width: calc(100% - 24px); padding-top: 20px; }.page-head h1 { font-size: 27px; }.setup-row,.session-fields { grid-template-columns: 1fr; }.session-card { padding: 15px; } }
</style>
