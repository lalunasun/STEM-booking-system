import { get, post } from '/@/utils/http/axios';

enum URL {
  list = '/CSAA/admin/student/list',
  creationLog = '/CSAA/admin/student/creationLog',
  expiryReport = '/CSAA/admin/student/expiryReport',
  teacherRenewalReport = '/CSAA/admin/student/teacherRenewalReport',
  renewalPlan = '/CSAA/admin/student/renewalPlan',
  detail = '/CSAA/admin/student/detail',
  commentList = '/CSAA/admin/student/comment/list',
  createComment = '/CSAA/admin/student/comment/create',
  importComments = '/CSAA/admin/student/comment/import',
  availableSlots = '/CSAA/admin/student/availableSlots',
  quickCreate = '/CSAA/admin/student/quickCreate',
  addCourse = '/CSAA/admin/student/addCourse',
  endCourse = '/CSAA/admin/student/endCourse',
  freezeCourse = '/CSAA/admin/student/freezeCourse',
  resumeCourse = '/CSAA/admin/student/resumeCourse',
  create = '/CSAA/admin/student/create',
  update = '/CSAA/admin/student/update',
  delete = '/CSAA/admin/student/delete',
}

const listApi = async (params: any) => get<any>({ url: URL.list, params, data: {}, headers: {} });
const creationLogApi = async () => get<any>({ url: URL.creationLog, params: {}, data: {}, headers: {} });
const expiryReportApi = async (params: any) => get<any>({ url: URL.expiryReport, params, data: {}, headers: {} });
const teacherRenewalReportApi = async (params: any) => get<any>({ url: URL.teacherRenewalReport, params, data: {}, headers: {} });
const saveRenewalPlanApi = async (data: any) => post<any>({ url: URL.renewalPlan, params: {}, data, headers: {} });
const detailApi = async (params: any) => get<any>({ url: URL.detail, params, data: {}, headers: {} });
const commentListApi = async (params: any) => get<any>({ url: URL.commentList, params, data: {}, headers: {} });
const createCommentApi = async (data: any) =>
  post<any>({ url: URL.createComment, params: {}, data, headers: {} });
const importCommentsApi = async (data: any) =>
  post<any>({ url: URL.importComments, params: {}, data, headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' } });
const availableSlotsApi = async (params: any) => get<any>({ url: URL.availableSlots, params, data: {}, headers: {} });
const quickCreateApi = async (data: any) =>
  post<any>({ url: URL.quickCreate, params: {}, data, headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' } });
const addCourseApi = async (data: any) =>
  post<any>({ url: URL.addCourse, params: {}, data, headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' } });
const endCourseApi = async (data: any) =>
  post<any>({ url: URL.endCourse, params: {}, data, headers: {} });
const freezeCourseApi = async (data: any) =>
  post<any>({ url: URL.freezeCourse, params: {}, data, headers: {} });
const resumeCourseApi = async (data: any) =>
  post<any>({ url: URL.resumeCourse, params: {}, data, headers: {} });
const createApi = async (data: any) =>
  post<any>({ url: URL.create, params: {}, data, headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' } });
const updateApi = async (params: any, data: any) =>
  post<any>({ url: URL.update, params, data, headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' } });
const deleteApi = async (params: any) => post<any>({ url: URL.delete, params, headers: {} });

export { listApi, creationLogApi, expiryReportApi, teacherRenewalReportApi, saveRenewalPlanApi, detailApi, commentListApi, createCommentApi, importCommentsApi, availableSlotsApi, quickCreateApi, addCourseApi, endCourseApi, freezeCourseApi, resumeCourseApi, createApi, updateApi, deleteApi };
