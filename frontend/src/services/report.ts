import request from './request';

export async function generateReport(data: {
  scope: string;
  channel_id?: number;
  report_type?: string;
  course_type?: string;
  course_id?: number;
  student_id?: number;
  prompt_template_id?: number;
}) {
  return request.post('/api/reports/generate', data);
}

export async function getReports() {
  return request.get('/api/reports');
}

export async function getReport(id: number) {
  return request.get(`/api/reports/${id}`);
}

export async function retryReport(id: number) {
  return request.post(`/api/reports/${id}/retry`);
}

export async function pushReportToFeishu(id: number) {
  return request.post(`/api/reports/${id}/push-feishu`);
}
