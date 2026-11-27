import { get, post } from '/@/utils/http/axios';

enum URL {
  sections = '/CSAA/admin/room3Assignment/sections',
  assignStudent = '/CSAA/admin/room3Assignment/assignStudent',
  changeSectionTeacher = '/CSAA/admin/room3Assignment/changeSectionTeacher',
}

const sectionsApi = async (params: any) =>
  get<any>({ url: URL.sections, params, data: {}, headers: {} });

const assignStudentApi = async (data: any) =>
  post<any>({
    url: URL.assignStudent,
    params: {},
    data,
    headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' },
  });

const assignTemporaryStudentApi = async (data: any) =>
  post<any>({
    url: '/CSAA/admin/room3Assignment/assignTemporaryStudent',
    params: {},
    data,
    headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' },
  });

const changeSectionTeacherApi = async (data: any) =>
  post<any>({
    url: URL.changeSectionTeacher,
    params: {},
    data,
    headers: { 'Content-Type': 'multipart/form-data;charset=utf-8' },
  });

export { sectionsApi, assignStudentApi, assignTemporaryStudentApi, changeSectionTeacherApi };
