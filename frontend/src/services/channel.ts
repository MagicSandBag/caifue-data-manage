import request from './request';

export async function getChannels(params?: { search?: string }) {
  return request.get('/api/channels', { params });
}

export async function createChannel(data: any) {
  return request.post('/api/channels', data);
}

export async function updateChannel(id: number, data: any) {
  return request.put(`/api/channels/${id}`, data);
}

export async function deleteChannel(id: number) {
  return request.delete(`/api/channels/${id}`);
}

export async function getChannelStudents(channelId: number) {
  return request.get(`/api/channels/${channelId}/students`);
}
