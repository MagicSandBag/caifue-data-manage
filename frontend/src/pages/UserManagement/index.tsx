import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Empty, Form, Input, message, Modal, Select, Space, Tag } from 'antd';
import { PlusOutlined, TeamOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getChannels, createChannel, updateChannel, deleteChannel } from '@/services/channel';

const typeLabels: Record<string, { label: string; color: string }> = {
  partner: { label: '合作主播', color: 'blue' },
  own: { label: '自有渠道', color: 'green' },
  class: { label: '班级', color: 'orange' },
  other: { label: '其他', color: 'default' },
};

interface ChannelItem {
  id: number;
  name: string;
  type: string;
  student_count: number;
  contact?: string;
  phone?: string;
  remark?: string;
}

const UserManagement = () => {
  const navigate = useNavigate();
  const [channels, setChannels] = useState<ChannelItem[]>([]);
  const [modalOpen, setModalOpen] = useState(false);
  const [editItem, setEditItem] = useState<ChannelItem | null>(null);
  const [deleteTarget, setDeleteTarget] = useState<ChannelItem | null>(null);
  const [form] = Form.useForm();

  const load = () => getChannels().then((res: unknown) => setChannels(Array.isArray(res) ? (res as ChannelItem[]) : []));
  useEffect(() => { load(); }, []);

  const handleSubmit = async () => {
    const values = await form.validateFields();
    if (editItem) {
      await updateChannel(editItem.id, values);
      message.success('更新成功');
    } else {
      await createChannel(values);
      message.success('创建成功');
    }
    setModalOpen(false);
    form.resetFields();
    setEditItem(null);
    load();
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    await deleteChannel(deleteTarget.id);
    message.success('已删除');
    setDeleteTarget(null);
    load();
  };

  const openCreate = () => {
    setEditItem(null);
    form.resetFields();
    setModalOpen(true);
  };

  const openEdit = (channel: ChannelItem) => {
    setEditItem(channel);
    form.setFieldsValue(channel);
    setModalOpen(true);
  };

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Channels"
        title="渠道与学员"
        description="按渠道组织学员、学习数据和运营跟进，先从渠道层面掌握班级和达人来源。"
        actions={<Button type="primary" icon={<PlusOutlined />} onClick={openCreate}>新增渠道</Button>}
      />

      <div className="toolbar">
        <div className="toolbar__left">
          <Input.Search
            placeholder="搜索渠道名称"
            style={{ width: 320 }}
            allowClear
            onSearch={(value) => getChannels({ search: value }).then((res: unknown) => setChannels(Array.isArray(res) ? (res as ChannelItem[]) : []))}
          />
        </div>
        <div className="toolbar__right">
          <span className="status-pill">渠道 {channels.length} 个</span>
        </div>
      </div>

      {channels.length === 0 ? (
        <SurfaceCard>
          <Empty description="暂无渠道，点击右上角新增" />
        </SurfaceCard>
      ) : (
        <div className="card-grid">
          {channels.map((channel) => {
            const type = typeLabels[channel.type] || typeLabels.other;
            return (
              <article
                key={channel.id}
                className="entity-card"
                onClick={() => navigate(`/user-management/${channel.id}`)}
              >
                <div className="entity-card__header">
                  <h2 className="entity-card__title">{channel.name}</h2>
                  <Tag color={type.color}>{type.label}</Tag>
                </div>
                <div className="entity-card__meta">
                  <span>学员数：<strong>{channel.student_count}</strong></span>
                  {channel.contact && <span>联系人：{channel.contact}</span>}
                  {channel.phone && <span>电话：{channel.phone}</span>}
                  {channel.remark && <span>{channel.remark}</span>}
                </div>
                <div className="entity-card__footer" onClick={(event) => event.stopPropagation()}>
                  <Button type="link" size="small" icon={<TeamOutlined />} onClick={() => navigate(`/user-management/${channel.id}`)}>
                    学员 ({channel.student_count})
                  </Button>
                  <Space size={4}>
                    <Button type="link" size="small" onClick={() => openEdit(channel)}>编辑</Button>
                    <Button type="link" size="small" danger onClick={() => setDeleteTarget(channel)}>删除</Button>
                  </Space>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <Modal title={editItem ? '编辑渠道' : '新增渠道'} open={modalOpen} onOk={handleSubmit} onCancel={() => setModalOpen(false)}>
        <Form form={form} layout="vertical">
          <Form.Item name="name" label="渠道名称" rules={[{ required: true, message: '请输入渠道名称' }]}>
            <Input />
          </Form.Item>
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select options={[
              { value: 'partner', label: '合作主播' },
              { value: 'own', label: '自有渠道' },
              { value: 'class', label: '班级' },
              { value: 'other', label: '其他' },
            ]} />
          </Form.Item>
          <Form.Item name="contact" label="联系人"><Input /></Form.Item>
          <Form.Item name="phone" label="联系方式"><Input /></Form.Item>
          <Form.Item name="remark" label="备注"><Input.TextArea /></Form.Item>
        </Form>
      </Modal>

      <Modal
        title="确认删除"
        open={!!deleteTarget}
        okText="删除"
        cancelText="取消"
        okButtonProps={{ danger: true }}
        onOk={confirmDelete}
        onCancel={() => setDeleteTarget(null)}
      >
        <p>确认删除渠道「{deleteTarget?.name}」？</p>
        <p className="muted-text">删除后该渠道下所有学员数据将一并清除，不可恢复。</p>
      </Modal>
    </div>
  );
};

export default UserManagement;
