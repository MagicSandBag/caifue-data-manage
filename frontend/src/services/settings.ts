import request from './request';

export async function getAISettings() {
  return request.get('/api/settings/ai');
}

export async function updateAISettings(data: { provider: string; base_url: string; api_key: string; model: string }) {
  return request.put('/api/settings/ai', data);
}

export async function testAIConnection() {
  return request.post('/api/settings/ai/test');
}

export async function getFeishuSettings() {
  return request.get('/api/settings/feishu');
}

export async function updateFeishuSettings(data: {
  app_id: string;
  app_secret: string;
  folder_token: string;
  auth_mode?: string;
  redirect_uri?: string;
  oauth_scope?: string;
}) {
  return request.put('/api/settings/feishu', data);
}

export async function authorizeFeishuUser(data: { code: string; redirect_uri?: string; code_verifier?: string }) {
  return request.post('/api/settings/feishu/user-authorize', data);
}

export async function testFeishuConnection() {
  return request.post('/api/settings/feishu/test');
}

export async function getPromptTemplates(type?: string) {
  return request.get('/api/settings/prompts', { params: { type } });
}

export async function createPromptTemplate(data: any) {
  return request.post('/api/settings/prompts', data);
}

export async function updatePromptTemplate(id: number, data: any) {
  return request.put(`/api/settings/prompts/${id}`, data);
}

export async function deletePromptTemplate(id: number) {
  return request.delete(`/api/settings/prompts/${id}`);
}
