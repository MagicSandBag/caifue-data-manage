import React, { useEffect, useState } from 'react';
import { Alert, Button, Form, Input, Select, Space, message } from 'antd';
import { CheckCircleOutlined, CloseCircleOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getAISettings, updateAISettings, testAIConnection } from '@/services/settings';

const AISettings: React.FC = () => {
  const [form] = Form.useForm();
  const [testing, setTesting] = useState(false);
  const [testResult, setTestResult] = useState<{ success: boolean; message: string } | null>(null);

  useEffect(() => {
    getAISettings().then((data: any) => {
      if (data && data.id) {
        const rest = { ...data };
        delete rest.api_key_preview;
        form.setFieldsValue(rest);
      }
    });
  }, [form]);

  const handleSave = async () => {
    const values = await form.validateFields();
    await updateAISettings(values);
    setTestResult(null);
    message.success('保存成功');
  };

  const handleTest = async () => {
    setTesting(true);
    setTestResult(null);
    try {
      const res: any = await testAIConnection();
      setTestResult({ success: res.success, message: res.message });
    } catch {
      setTestResult({ success: false, message: '请求失败，请检查网络或配置' });
    }
    setTesting(false);
  };

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Settings"
        title="AI 接口配置"
        description="支持 OpenAI 兼容协议，可接入 DeepSeek、通义千问或自定义模型服务。"
      />

      <SurfaceCard title="模型连接" description="API Key 留空时不覆盖已保存密钥，保存后可立即测试连接。">
        <Form form={form} layout="vertical" style={{ maxWidth: 680 }}>
          <Form.Item name="provider" label="API 提供商" rules={[{ required: true }]}>
            <Select options={[
              { value: 'openai', label: 'OpenAI' },
              { value: 'deepseek', label: 'DeepSeek' },
              { value: 'qwen', label: '通义千问' },
              { value: 'custom', label: '自定义' },
            ]} />
          </Form.Item>
          <Form.Item name="base_url" label="API Base URL" rules={[{ required: true }]}>
            <Input placeholder="https://api.openai.com/v1" />
          </Form.Item>
          <Form.Item name="api_key" label="API Key">
            <Input.Password placeholder={form.getFieldValue('id') ? '已保存，留空则不修改' : '请输入 API Key'} />
          </Form.Item>
          <Form.Item name="model" label="模型名称" rules={[{ required: true }]}>
            <Input placeholder="gpt-4o / deepseek-chat" />
          </Form.Item>
          <Form.Item>
            <Space>
              <Button type="primary" onClick={handleSave}>保存配置</Button>
              <Button loading={testing} onClick={handleTest}>测试连接</Button>
            </Space>
          </Form.Item>
        </Form>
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

export default AISettings;
