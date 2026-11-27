import { get, post } from '/@/utils/http/axios';

const templatesApi = async () =>
  get<any>({ url: '/CSAA/admin/trialBooking/templates', params: {}, data: {}, headers: {} });
const teachersApi = async () =>
  get<any>({ url: '/CSAA/admin/trialBooking/teachers', params: {}, data: {}, headers: {} });
const optionsApi = async (params: { subject: string; date: string; mode?: 'existing' | 'flexible'; duration?: number; course?: string; start_interval?: number; student_id?: number; session_id?: number }) =>
  get<any>({ url: '/CSAA/admin/trialBooking/options', params, data: {}, headers: {} });
const listApi = async (studentId: number) =>
  get<any>({ url: '/CSAA/admin/trialBooking/list', params: { student_id: studentId }, data: {}, headers: {} });
const reportApi = async () =>
  get<any>({ url: '/CSAA/admin/trialBooking/report', params: {}, data: {}, headers: {} });
const createApi = async (data: any) =>
  post<any>({ url: '/CSAA/admin/trialBooking/create', params: {}, data, headers: {} });
const rescheduleApi = async (data: any) =>
  post<any>({ url: '/CSAA/admin/trialBooking/reschedule', params: {}, data, headers: {} });
const updateTeacherApi = async (sessionId: number, teacherName: string) =>
  post<any>({
    url: '/CSAA/admin/trialBooking/teacher',
    params: {},
    data: { session_id: sessionId, teacher_name: teacherName },
    headers: {},
  });
const recordOutcomeApi = async (packageKey: string, outcomeStatus: string, note: string) =>
  post<any>({
    url: '/CSAA/admin/trialBooking/outcome',
    params: {},
    data: { package_key: packageKey, outcome_status: outcomeStatus, note },
    headers: {},
  });
const cancelApi = async (packageKey: string) =>
  post<any>({ url: '/CSAA/admin/trialBooking/cancel', params: {}, data: { package_key: packageKey }, headers: {} });

export { templatesApi, teachersApi, optionsApi, listApi, reportApi, createApi, rescheduleApi, updateTeacherApi, recordOutcomeApi, cancelApi };
