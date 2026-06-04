import request from './request';

export async function getCourses(params?: any) {
  return request.get('/api/courses', { params });
}

export async function createCourse(data: any) {
  return request.post('/api/courses', data);
}

export async function updateCourse(id: number, data: any) {
  return request.put(`/api/courses/${id}`, data);
}

export async function deleteCourse(id: number) {
  return request.delete(`/api/courses/${id}`);
}

export async function getCourseStats(courseId: number) {
  return request.get(`/api/courses/${courseId}/stats`);
}

export async function getNextLessonNo(channelId: number, type: string) {
  return request.get('/api/courses/next-lesson-no', { params: { channel_id: channelId, type } });
}

export async function getChannelCalendar(channelId: number, year: number, month: number) {
  return request.get(`/api/courses/channel/${channelId}/calendar`, { params: { year, month } });
}

export async function syncRecordedSchedule(channelId: number) {
  return request.post(`/api/courses/channel/${channelId}/sync-recorded-schedule`);
}

export async function getChannelReport(channelId: number, courseId?: number) {
  return request.get(`/api/courses/channel/${channelId}/report`, { params: courseId ? { course_id: courseId } : {} });
}
