import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Button, Empty, Form, Input, Modal, Select, Space, Tag } from 'antd';
import { ArrowRightOutlined, PhoneOutlined, PlusOutlined, TeamOutlined, UserOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getChannels, createChannel, updateChannel, deleteChannel } from '@/services/channel';
import { toastError, toastSuccess } from '@/utils/feedback';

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
  const [saving, setSaving] = useState(false);
  const [deleting, setDeleting] = useState(false);
  const [form] = Form.useForm();

  const load = () => getChannels().then((res: unknown) => setChannels(Array.isArray(res) ? (res as ChannelItem[]) : []));
  useEffect(() => { load(); }, []);

  const handleSubmit = async () => {
    setSaving(true);
    try {
      const values = await form.validateFields();
      if (editItem) {
        const res = await updateChannel(editItem.id, values);
        toastSuccess(res, '渠道更新成功');
      } else {
        const res = await createChannel(values);
        toastSuccess(res, '渠道创建成功');
      }
      setModalOpen(false);
      form.resetFields();
      setEditItem(null);
      load();
    } catch (error: any) {
      toastError(error, editItem ? '渠道更新失败' : '渠道创建失败');
    } finally {
      setSaving(false);
    }
  };

  const confirmDelete = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const res = await deleteChannel(deleteTarget.id);
      toastSuccess(res, '渠道已删除');
      setDeleteTarget(null);
      load();
    } catch (error: any) {
      toastError(error, '渠道删除失败');
    } finally {
      setDeleting(false);
    }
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
        <div className="channel-card-grid">
          {channels.map((channel) => {
            const type = typeLabels[channel.type] || typeLabels.other;
            return (
              <article
                key={channel.id}
                className="channel-card"
                onClick={() => navigate(`/user-management/${channel.id}`)}
              >
                <div className="channel-card__header">
                  <div>
                    <span className="channel-card__eyebrow">Channel</span>
                    <h2>{channel.name}</h2>
                  </div>
                  <Tag color={type.color}>{type.label}</Tag>
                </div>

                <div className="channel-card__body">
                  <div className="channel-card__metric">
                    <span>在读学员</span>
                    <strong>{channel.student_count}</strong>
                  </div>
                  <div className="channel-card__info">
                    <span><UserOutlined /> {channel.contact || '未填写联系人'}</span>
                    <span><PhoneOutlined /> {channel.phone || '未填写联系方式'}</span>
                  </div>
                  {channel.remark && <p>{channel.remark}</p>}
                </div>

                <div className="channel-card__footer" onClick={(event) => event.stopPropagation()}>
                  <Button type="primary" size="small" icon={<TeamOutlined />} onClick={() => navigate(`/user-management/${channel.id}`)}>
                    管理学员
                  </Button>
                  <Space size={2}>
                    <Button type="text" size="small" onClick={() => openEdit(channel)}>编辑</Button>
                    <Button type="text" size="small" danger onClick={() => setDeleteTarget(channel)}>删除</Button>
                  </Space>
                  <ArrowRightOutlined className="channel-card__arrow" />
                </div>
              </article>
            );
          })}
        </div>
      )}

      <Modal title={editItem ? '编辑渠道' : '新增渠道'} open={modalOpen} onOk={handleSubmit} onCancel={() => setModalOpen(false)} confirmLoading={saving}>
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
        confirmLoading={deleting}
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
