import React, { useEffect, useState } from 'react';
import { Alert, Button, Form, Input, Space, Typography, message } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined, SendOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getFeishuSettings, testFeishuConnection, updateFeishuSettings } from '@/services/settings';

const { Paragraph, Text } = Typography;

const FeishuSettings: React.FC = () => {
  const [form] = Form.useForm();
  const [testing, setTesting] = useState(false);
  const [secretPreview, setSecretPreview] = useState('');
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);

  useEffect(() => {
    getFeishuSettings().then((data: any) => {
      if (data) {
        form.setFieldsValue({
          app_id: data.app_id || '',
          app_secret: '',
          folder_token: data.folder_token || '',
        });
        setSecretPreview(data.app_secret_preview || '');
      }
    });
  }, [form]);

  const handleSave = async () => {
    const values = await form.validateFields();
    await updateFeishuSettings(values);
    const latest: any = await getFeishuSettings();
    setSecretPreview(latest?.app_secret_preview || '');
    form.setFieldValue('app_secret', '');
    setTestResult(null);
    message.success('飞书配置已保存');
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res: any = await testFeishuConnection();
      setTestResult({ success: res.success, message: res.message });
    } catch (error: any) {
      setTestResult({
        success: false,
        message: error?.response?.data?.detail || '飞书连接测试失败，请检查 App ID、App Secret 和应用权限',
      });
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
              tooltip="填写后报告会创建到指定飞书文件夹；不填则由飞书按应用默认位置处理"
            >
              <Input placeholder="从飞书文件夹 URL 中复制 folder_token" />
            </Form.Item>
            <Form.Item>
              <Space>
                <Button type="primary" onClick={handleSave}>保存配置</Button>
                <Button loading={testing} onClick={handleTest}>测试连接</Button>
              </Space>
            </Form.Item>
          </Form>

          <div className="settings-guide-card">
            <Text strong>使用前检查</Text>
            <Paragraph>
              飞书应用需要具备云文档创建和编辑权限，并完成企业内启用。若填写目标文件夹 token，
              应用还需要有该文件夹的访问权限。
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
