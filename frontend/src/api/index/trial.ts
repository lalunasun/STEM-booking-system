import { get, post } from '/@/utils/http/axios';

enum URL {
  create = '/CSAA/index/trial/create',
  templates = '/CSAA/index/trial/templates',
  options = '/CSAA/index/trial/options',
  createPackage = '/CSAA/index/trial/createPackage',
}

const createTrialRequestApi = async (data: any) =>
  post<any>({ url: URL.create, data, headers: {} });

const listTrialTemplatesApi = async () =>
  get<any>({ url: URL.templates, params: {}, data: {}, headers: {} });

const listTrialOptionsApi = async (params: any) =>
  get<any>({ url: URL.options, params, data: {}, headers: {} });

const createTrialPackageApi = async (data: any) =>
  post<any>({ url: URL.createPackage, data, headers: { 'Content-Type': 'application/json' } });

export { createTrialRequestApi, listTrialTemplatesApi, listTrialOptionsApi, createTrialPackageApi };
