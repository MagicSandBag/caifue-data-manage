import request from './request';

export async function getStudents(params?: any) {
  return request.get('/api/students', { params });
}

export async function createStudent(data: any) {
  return request.post('/api/students', data);
}

export async function updateStudent(id: number, data: any) {
  return request.put(`/api/students/${id}`, data);
}

export async function deleteStudent(id: number) {
  return request.delete(`/api/students/${id}`);
}

export async function getStudentRecords(studentId: number) {
  return request.get(`/api/students/${studentId}/records`);
}

export async function addStudentNote(studentId: number, data: { content: string; operator?: string }) {
  return request.post(`/api/students/${studentId}/notes`, data);
}

export async function previewStudents(channelId: number, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('channel_id', String(channelId));
  return request.post('/api/students/import/preview', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}

export async function importStudents(channelId: number, file: File) {
  const formData = new FormData();
  formData.append('file', file);
  formData.append('channel_id', String(channelId));
  return request.post('/api/students/import', formData, {
    headers: { 'Content-Type': 'multipart/form-data' },
  });
}
