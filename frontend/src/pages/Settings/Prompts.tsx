import React, { useEffect, useState } from 'react';
import { Button, Form, Input, Modal, Select, Space, Switch, Table, Tag } from 'antd';
import { PlusOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getPromptTemplates, createPromptTemplate, updatePromptTemplate, deletePromptTemplate } from '@/services/settings';
import { toastError, toastSuccess } from '@/utils/feedback';

const typeLabels: Record<string, string> = { single_course: '单课报告', overall: '综合报告', student: '学员报告' };

const Prompts: React.FC = () => {
  const [templates, setTemplates] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [editItem, setEditItem] = useState<any>(null);
  const [form] = Form.useForm();

  const load = async () => {
    setLoading(true);
    try {
      const res: unknown = await getPromptTemplates();
      setTemplates(Array.isArray(res) ? res : []);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { load(); }, []);

  const openCreate = () => {
    setEditItem(null);
    form.resetFields();
    setModalOpen(true);
  };

  const handleSubmit = async () => {
    setSaving(true);
    try {
      const values = await form.validateFields();
      if (editItem) {
        const res = await updatePromptTemplate(editItem.id, values);
        toastSuccess(res, '提示词模板保存成功');
      } else {
        const res = await createPromptTemplate(values);
        toastSuccess(res, '提示词模板创建成功');
      }
      setModalOpen(false);
      form.resetFields();
      setEditItem(null);
      load();
    } catch (error: any) {
      toastError(error, '提示词模板保存失败');
    } finally {
      setSaving(false);
    }
  };

  const columns = [
    { title: '名称', dataIndex: 'name', key: 'name' },
    { title: '类型', dataIndex: 'type', key: 'type', render: (type: string) => typeLabels[type] || type },
    { title: '默认', dataIndex: 'is_default', key: 'is_default', render: (value: boolean) => value ? <Tag color="blue">默认</Tag> : '-' },
    { title: '更新时间', dataIndex: 'updated_at', key: 'updated_at' },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => (
        <Space>
          <Button type="link" size="small" onClick={() => { setEditItem(record); form.setFieldsValue(record); setModalOpen(true); }}>编辑</Button>
          <Button
            type="link"
            size="small"
            danger
            onClick={() => Modal.confirm({
              title: '确认删除？',
              onOk: async () => {
                try {
                  const res = await deletePromptTemplate(record.id);
                  toastSuccess(res, '提示词模板已删除');
                  load();
                } catch (error: any) {
                  toastError(error, '提示词模板删除失败');
                  throw error;
                }
              },
            })}
          >
            删除
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Prompts"
        title="提示词管理"
        description="维护 AI 报告的分析要求和输出格式，系统会自动拼接真实课程数据。"
        actions={<Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增模板</Button>}
      />

      <SurfaceCard title="提示词模板" description="默认模板会优先用于对应报告类型，也可以在生成报告时手动选择。">
        <Table columns={columns} dataSource={templates} rowKey="id" loading={loading} />
      </SurfaceCard>

      <Modal
        title={editItem ? '编辑提示词' : '新增提示词'}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => setModalOpen(false)}
        confirmLoading={saving}
        width={760}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="模板名称" rules={[{ required: true }]}><Input /></Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { value: 'single_course', label: '单课报告' },
              { value: 'overall', label: '综合报告' },
              { value: 'student', label: '学员报告' },
            ]} />
          </Form.Item>
          <Form.Item name="is_default" label="设为默认" valuePropName="checked"><Switch /></Form.Item>
          <Form.Item
            name="content"
            label="提示词内容"
            rules={[{ required: true }]}
            extra="系统会自动在提示词前拼接当前课程的实际数据，你只需写分析要求和输出格式。"
          >
            <Input.TextArea rows={14} placeholder={"请根据以上课程数据，生成一份分析报告，包含以下内容：\n1. 整体到课情况分析\n2. 学员学习情况总结\n3. 改进建议"} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default Prompts;
