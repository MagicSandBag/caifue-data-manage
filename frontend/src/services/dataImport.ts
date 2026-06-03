import request from './request';

// ─── 直播数据导入 ───

export async function uploadFile(file: File) {
  const formData = new FormData();
  formData.append('file', file);
  return request.post('/api/import/upload', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
}

export async function parseImport(fileId: string, courseId: number, channelId: number) {
  return request.post('/api/import/parse', null, { params: { file_id: fileId, course_id: courseId, channel_id: channelId } });
}

export async function confirmImport(fileId: string, courseId: number, channelId: number, rows: any[]) {
  return request.post('/api/import/confirm', rows, { params: { file_id: fileId, course_id: courseId, channel_id: channelId } });
}

// ─── 录播数据导入 ───

export async function parseRecordedImport(channelId: number, courseId: number, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('channel_id', String(channelId));
  formData.append('course_id', String(courseId));
  return request.post('/api/import/recorded/parse', formData, { headers: { 'Content-Type': 'multipart/form-data' } });
}

export async function confirmRecordedImport(channelId: number, courseId: number, rows: any[]) {
  const formData = new FormData();
  formData.append('channel_id', String(channelId));
  formData.append('course_id', String(courseId));
  formData.append('rows', JSON.stringify(rows));
  return request.post('/api/import/recorded/confirm', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

// ─── 渠道维度记录查询 ───

export async function getChannelRecords(channelId: number, params?: { course_id?: number; type?: string }) {
  return request.get(`/api/channels/${channelId}/records`, { params });
}

// ─── 导入历史 ───

export async function getImportLogs(courseId?: number, channelId?: number) {
  return request.get('/api/import/logs', { params: { course_id: courseId, channel_id: channelId } });
}

export async function rollbackImport(logId: number) {
  return request.post(`/api/import/${logId}/rollback`);
}
