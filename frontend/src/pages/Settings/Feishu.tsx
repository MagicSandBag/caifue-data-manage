import React, { useEffect, useState } from 'react';
import { Alert, Button, Form, Input, Space, Typography } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined, SendOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { authorizeFeishuUser, getFeishuSettings, testFeishuConnection, updateFeishuSettings } from '@/services/settings';
import { toastBackendResult, toastError, toastInfo, toastSuccess, toastWarning } from '@/utils/feedback';

const { Paragraph, Text } = Typography;
const DEFAULT_SCOPE = 'offline_access docx:document:create docx:document:write_only';

const extractFeishuFolderToken = (value?: string) => {
  const raw = (value || '').trim();
  if (!raw) return '';
  const match = raw.match(/[?&]folder_token=([A-Za-z0-9_-]+)/)
    || raw.match(/\/folder\/([A-Za-z0-9_-]+)/)
    || raw.match(/(fld[A-Za-z0-9_-]+)/);
  return match ? match[1] : raw;
};

const FeishuSettings: React.FC = () => {
  const [form] = Form.useForm();
  const [saving, setSaving] = useState(false);
  const [authorizing, setAuthorizing] = useState(false);
  const [testing, setTesting] = useState(false);
  const [secretPreview, setSecretPreview] = useState('');
  const [userAuthorized, setUserAuthorized] = useState(false);
  const [tokenOwner, setTokenOwner] = useState('');
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);

  useEffect(() => {
    getFeishuSettings().then((data: any) => {
      if (data) {
        form.setFieldsValue({
          app_id: data.app_id || '',
          app_secret: '',
          folder_token: data.folder_token || '',
          redirect_uri: data.redirect_uri || `${window.location.origin}/settings/feishu`,
          oauth_scope: data.oauth_scope || DEFAULT_SCOPE,
        });
        setSecretPreview(data.app_secret_preview || '');
        setUserAuthorized(!!data.user_authorized);
        setTokenOwner(data.token_owner || '');
      }
    });
  }, [form]);

  useEffect(() => {
    const code = new URLSearchParams(window.location.search).get('code');
    if (code) {
      form.setFieldValue('authorization_code', code);
      toastInfo('已获取飞书授权码，请点击“完成用户授权”');
    }
  }, [form]);

  const getCleanSettingsValues = async () => {
    const values = await form.validateFields();
    const { authorization_code: _authorizationCode, code_verifier: _codeVerifier, ...settings } = values;
    return {
      ...settings,
      auth_mode: 'user',
      folder_token: extractFeishuFolderToken(settings.folder_token),
      redirect_uri: settings.redirect_uri || `${window.location.origin}/settings/feishu`,
      oauth_scope: settings.oauth_scope || DEFAULT_SCOPE,
    };
  };

  const handleSave = async () => {
    setSaving(true);
    try {
      const values = await getCleanSettingsValues();
      const saved = await updateFeishuSettings(values);
      const latest: any = await getFeishuSettings();
      setSecretPreview(latest?.app_secret_preview || '');
      form.setFieldsValue({
        app_id: latest?.app_id || values.app_id,
        app_secret: '',
        folder_token: latest?.folder_token || '',
        redirect_uri: latest?.redirect_uri || values.redirect_uri,
        oauth_scope: latest?.oauth_scope || values.oauth_scope,
      });
      setUserAuthorized(!!latest?.user_authorized);
      setTokenOwner(latest?.token_owner || '');
      setTestResult(null);
      toastSuccess(saved, '飞书配置保存成功');
    } catch (error: any) {
      toastError(error, '飞书配置保存失败');
    } finally {
      setSaving(false);
    }
  };

  const handleOpenAuthUrl = async () => {
    try {
      const values = await getCleanSettingsValues();
      if (!values.app_id) {
        toastWarning('请先填写 App ID');
        return;
      }
      const url = new URL('https://accounts.feishu.cn/open-apis/authen/v1/authorize');
      url.searchParams.set('response_type', 'code');
      url.searchParams.set('client_id', values.app_id);
      url.searchParams.set('redirect_uri', values.redirect_uri);
      url.searchParams.set('scope', values.oauth_scope || DEFAULT_SCOPE);
      url.searchParams.set('state', 'caifue_feishu_user_auth');
      window.open(url.toString(), '_blank', 'noopener,noreferrer');
      toastInfo('请在新窗口完成飞书授权，授权后复制或自动带回 code');
    } catch (error: any) {
      toastError(error, '请先补全飞书配置');
    }
  };

  const handleAuthorizeUser = async () => {
    const code = form.getFieldValue('authorization_code')?.trim();
    if (!code) {
      toastWarning('请先粘贴飞书授权码 code');
      return;
    }

    setAuthorizing(true);
    try {
      const values = await getCleanSettingsValues();
      await updateFeishuSettings(values);
      const latest: any = await authorizeFeishuUser({
        code,
        redirect_uri: values.redirect_uri,
        code_verifier: form.getFieldValue('code_verifier')?.trim() || undefined,
      });
      setSecretPreview(latest?.app_secret_preview || secretPreview);
      setUserAuthorized(!!latest?.user_authorized);
      setTokenOwner(latest?.token_owner || '');
      form.setFieldsValue({
        app_secret: '',
        authorization_code: '',
        code_verifier: '',
      });
      toastSuccess(latest, '飞书用户授权成功，后续同步将使用用户身份');
    } catch (error: any) {
      toastError(error, '飞书用户授权失败');
    } finally {
      setAuthorizing(false);
    }
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res: any = await testFeishuConnection();
      setTestResult({ success: res.success, message: res.message });
      toastBackendResult(res, '飞书连接成功', '飞书连接失败');
    } catch (error: any) {
      const detail = error?.response?.data?.detail || '飞书连接测试失败，请检查 App ID、App Secret 和应用权限';
      setTestResult({ success: false, message: detail });
      toastError(error, detail);
    } finally {
      setTesting(false);
    }
  };

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Feishu"
        title="飞书配置"
        description="配置飞书自建应用后，已生成的学情报告可以一键推送为飞书云文档。"
      />

      <SurfaceCard
        title="飞书文档推送"
        description="用于创建云文档并写入报告正文。App Secret 留空保存时会沿用旧密钥。"
        extra={<SendOutlined style={{ color: '#14b8a6', fontSize: 22 }} />}
      >
        <div className="settings-two-column">
          <Form form={form} layout="vertical" className="settings-form">
            <Form.Item name="app_id" label="App ID" rules={[{ required: true, message: '请输入飞书 App ID' }]}>
              <Input placeholder="cli_xxxxxxxxxxxxxxxx" />
            </Form.Item>
            <Form.Item
              name="app_secret"
              label={secretPreview ? `App Secret（已保存：${secretPreview}）` : 'App Secret'}
              tooltip="留空保存时不会覆盖已经保存的 App Secret"
              rules={secretPreview ? [] : [{ required: true, message: '请输入飞书 App Secret' }]}
            >
              <Input.Password placeholder={secretPreview ? '已保存，留空则不修改' : '请输入飞书 App Secret'} />
            </Form.Item>
            <Form.Item
              name="folder_token"
              label="目标文件夹 Token（可选）"
              tooltip="可直接粘贴飞书文件夹 URL，系统会自动提取 folder token"
            >
              <Input placeholder="粘贴飞书文件夹 URL，或填写 folder_token" />
            </Form.Item>
            <Form.Item name="redirect_uri" label="用户授权回调地址" rules={[{ required: true, message: '请输入授权回调地址' }]}>
              <Input placeholder="例如 http://127.0.0.1:5173/settings/feishu，需在飞书后台配置为重定向 URL" />
            </Form.Item>
            <Form.Item name="oauth_scope" label="用户授权 Scope" tooltip="默认包含 offline_access，便于自动刷新用户 token">
              <Input placeholder={DEFAULT_SCOPE} />
            </Form.Item>
            <Form.Item name="authorization_code" label="飞书授权码 code">
              <Input placeholder="完成用户授权后，将回调 URL 中的 code 粘贴到这里" />
            </Form.Item>
            <Form.Item name="code_verifier" label="Code Verifier（可选）" tooltip="如果你的飞书 OAuth 配置启用了 PKCE，需要填写。默认不需要。">
              <Input placeholder="未启用 PKCE 可留空" />
            </Form.Item>
            <Form.Item>
              <Space wrap>
                <Button type="primary" loading={saving} onClick={handleSave}>保存配置</Button>
                <Button loading={testing} onClick={handleTest}>测试连接</Button>
                <Button onClick={handleOpenAuthUrl}>打开用户授权链接</Button>
                <Button type="primary" ghost loading={authorizing} onClick={handleAuthorizeUser}>完成用户授权</Button>
              </Space>
            </Form.Item>
          </Form>

          <div className="settings-guide-card">
            <Text strong>使用前检查</Text>
            <Paragraph>
              当前同步使用用户身份。飞书应用需要开通 docs:document:create 权限，并配置上方回调地址。
              授权用户需要对目标文件夹有编辑权限，文档会以该用户为所有者创建。
            </Paragraph>
            <Text strong>授权状态</Text>
            <Paragraph>
              {userAuthorized ? `已完成用户授权${tokenOwner ? `：${tokenOwner}` : ''}` : '未完成用户授权。请先打开用户授权链接并完成授权。'}
            </Paragraph>
            <Text strong>后续使用</Text>
            <Paragraph>
              生成学情报告后，在报告列表点击“推送飞书”。系统会创建一篇飞书文档，并将报告正文写入文档。
            </Paragraph>
          </div>
        </div>

        {testResult && (
          <Alert
            style={{ marginTop: 16 }}
            type={testResult.success ? 'success' : 'error'}
            icon={testResult.success ? <CheckCircleOutlined /> : <CloseCircleOutlined />}
            showIcon
            message={testResult.success ? '连接成功' : '连接失败'}
            description={testResult.message}
          />
        )}
      </SurfaceCard>
    </div>
  );
};

export default FeishuSettings;
