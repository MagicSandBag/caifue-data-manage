import request from './request';

export async function getOverview() {
  return request.get('/api/dashboard/overview');
}

export async function getCharts() {
  return request.get('/api/dashboard/charts');
}

export async function getWorkbench() {
  return request.get('/api/dashboard/workbench');
}
