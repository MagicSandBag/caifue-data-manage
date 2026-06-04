import React, { useEffect, useMemo, useState } from 'react';
import { Alert, Button, Empty, Modal, Segmented, Select, Space, Steps, Table, Tag, Upload } from 'antd';
import { UploadOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import {
  confirmImport,
  confirmRecordedImport,
  getImportLogs,
  parseImport,
  parseRecordedImport,
  deleteImportLog,
  uploadFile,
} from '@/services/dataImport';
import { getChannels } from '@/services/channel';
import { getCourses } from '@/services/course';
import { toastError, toastSuccess, toastWarning } from '@/utils/feedback';

interface ChannelOption {
  id: number;
  name: string;
  type?: string;
  student_count?: number;
}

interface CourseOption {
  id: number;
  name: string;
  lesson_no?: string;
  channel_id?: number;
  type?: 'live' | 'recorded';
}

type ImportType = 'live' | 'recorded';

const DataImport: React.FC = () => {
  const [step, setStep] = useState(0);
  const [channels, setChannels] = useState<ChannelOption[]>([]);
  const [courses, setCourses] = useState<CourseOption[]>([]);
  const [channelId, setChannelId] = useState<number | null>(null);
  const [courseId, setCourseId] = useState<number | null>(null);
  const [importType, setImportType] = useState<ImportType>('live');
  const [fileId, setFileId] = useState('');
  const [parsedRows, setParsedRows] = useState<any[]>([]);
  const [parsing, setParsing] = useState(false);
  const [confirming, setConfirming] = useState(false);
  const [logs, setLogs] = useState<any[]>([]);
  const [deleteTarget, setDeleteTarget] = useState<any | null>(null);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    getChannels().then((res: unknown) => setChannels(Array.isArray(res) ? (res as ChannelOption[]) : []));
  }, []);

  useEffect(() => {
    if (!channelId) {
      setCourses([]);
      setLogs([]);
      return;
    }

    setCourses([]);
    setCourseId(null);
    setFileId('');
    setParsedRows([]);
    setStep(0);

    getCourses({ channel_id: channelId }).then((res: unknown) => {
      setCourses(Array.isArray(res) ? (res as CourseOption[]) : []);
    });
    getImportLogs(undefined, channelId).then((res: unknown) => {
      setLogs(Array.isArray(res) ? (res as any[]) : []);
    });
  }, [channelId]);

  const selectedChannel = channels.find((channel) => channel.id === channelId);
  const filteredCourses = useMemo(
    () => courses.filter((course) => course.type === importType),
    [courses, importType]
  );
  const selectedCourse = filteredCourses.find((course) => course.id === courseId);

  const refreshLogs = () => {
    if (!channelId) return;
    getImportLogs(undefined, channelId).then((res: unknown) => setLogs(Array.isArray(res) ? (res as any[]) : []));
  };

  const resetImportState = () => {
    setStep(0);
    setFileId('');
    setParsedRows([]);
    setParsing(false);
    setConfirming(false);
  };

  const handleTypeChange = (value: ImportType) => {
    setImportType(value);
    setCourseId(null);
    resetImportState();
  };

  const handleUpload = async (file: File) => {
    if (!channelId) { toastWarning('请先选择渠道'); return false; }
    if (!courseId || !selectedCourse) { toastWarning('请先选择课程'); return false; }

    setParsing(true);
    setStep(1);
    try {
      let rows: any[] = [];
      if (importType === 'live') {
        const uploaded: any = await uploadFile(file);
        setFileId(uploaded.file_id);
        const parsed: any = await parseImport(uploaded.file_id, courseId, channelId);
        rows = parsed.rows || [];
      } else {
        const parsed: any = await parseRecordedImport(channelId, courseId, file);
        rows = parsed.rows || [];
      }
      setParsedRows(rows);
      setStep(2);
      toastSuccess({ message: `解析完成，共 ${rows.length} 条记录，请预览后确认导入` }, '解析完成，请预览后确认导入');
    } catch (error: any) {
      toastError(error, '解析失败');
      resetImportState();
    } finally {
      setParsing(false);
    }
    return false;
  };

  const handleConfirm = async () => {
    if (!channelId || !courseId || !selectedCourse) { toastWarning('请先选择渠道和课程'); return; }
    setConfirming(true);
    try {
      let res: unknown;
      if (importType === 'live') {
        res = await confirmImport(fileId, courseId, channelId, parsedRows);
      } else {
        res = await confirmRecordedImport(channelId, courseId, parsedRows);
      }
      toastSuccess(res, '导入成功');
      resetImportState();
      refreshLogs();
    } catch (error: any) {
      toastError(error, '导入失败');
    } finally {
      setConfirming(false);
    }
  };

  const handleDeleteLog = async () => {
    if (!deleteTarget) return;
    setDeleting(true);
    try {
      const res: any = await deleteImportLog(deleteTarget.id);
      toastSuccess(res, `已删除 ${res?.deleted_records ?? 0} 条学习记录`);
      setDeleteTarget(null);
      refreshLogs();
    } catch (error: any) {
      toastError(error, '删除失败');
    } finally {
      setDeleting(false);
    }
  };

  const livePreviewColumns = [
    { title: '姓名', dataIndex: 'name', key: 'name' },
    { title: '手机号', dataIndex: 'phone', key: 'phone' },
    { title: '停留(秒)', dataIndex: 'stay_sec', key: 'stay_sec' },
    { title: '累计(秒)', dataIndex: 'total_sec', key: 'total_sec' },
    { title: '直播(秒)', dataIndex: 'live_sec', key: 'live_sec' },
    { title: '回放(秒)', dataIndex: 'replay_sec', key: 'replay_sec' },
    { title: '评论', dataIndex: 'comments', key: 'comments' },
    {
      title: '匹配',
      dataIndex: 'match_status',
      key: 'match_status',
      render: (status: string) => status === 'matched' ? <Tag color="green">已匹配</Tag> : <Tag color="blue">新学员</Tag>,
    },
  ];

  const recordedPreviewColumns = [
    { title: '昵称', dataIndex: 'name', key: 'name' },
    { title: '手机号', dataIndex: 'phone', key: 'phone' },
    { title: '播放进度', dataIndex: 'progress', key: 'progress', render: (value: number) => value != null ? `${value}%` : '-' },
    { title: '观看时长', dataIndex: 'duration_text', key: 'duration_text' },
    { title: '上次播放', dataIndex: 'last_play_time', key: 'last_play_time' },
    { title: '状态', dataIndex: 'completion_status', key: 'completion_status' },
    {
      title: '匹配',
      dataIndex: 'match_status',
      key: 'match_status',
      render: (status: string) => status === 'matched' ? <Tag color="green">已匹配</Tag> : <Tag color="blue">新学员</Tag>,
    },
  ];

  const logColumns = [
    { title: '时间', dataIndex: 'imported_at', key: 'imported_at' },
    { title: '文件', dataIndex: 'filename', key: 'filename', ellipsis: true },
    { title: '记录数', dataIndex: 'record_count', key: 'record_count' },
    { title: '匹配', dataIndex: 'matched_count', key: 'matched_count' },
    { title: '新建', dataIndex: 'new_count', key: 'new_count' },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => <Tag color={status === 'completed' ? 'green' : 'default'}>{status}</Tag>,
    },
    {
      title: '操作',
      key: 'action',
      render: (_: any, record: any) => record.status === 'completed'
        ? (
          <Button
            type="link"
            danger
            size="small"
            htmlType="button"
            onClick={(event) => {
              event.stopPropagation();
              setDeleteTarget(record);
            }}
          >
            删除
          </Button>
        )
        : '-',
    },
  ];

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Import"
        title="日常数据管理"
        description="先按渠道约束数据范围，再选择直播课或录播课，避免在大量渠道和课程中盲选。"
      />

      <SurfaceCard title="渠道优先导入" description="第一层选择渠道；第二层选择数据类型；第三层只显示该渠道下对应类型的课程。">
        <Steps
          current={step}
          items={[{ title: '选择渠道与课程' }, { title: '上传并解析' }, { title: '预览匹配' }, { title: '确认导入' }]}
          style={{ marginBottom: 24 }}
        />

        <div className="import-context">
          <div className="import-context__row import-context__row--primary">
            <Select
              placeholder="先选择渠道"
              className="import-context__channel"
              value={channelId}
              onChange={(value: number) => setChannelId(value)}
              showSearch
              optionFilterProp="label"
              options={channels.map((channel) => ({
                value: channel.id,
                label: `${channel.name}${channel.student_count != null ? ` · 在读 ${channel.student_count}人` : ''}`,
              }))}
            />

            <Segmented
              value={importType}
              onChange={(value) => handleTypeChange(value as ImportType)}
              options={[
                { label: '直播数据', value: 'live' },
                { label: '录播数据', value: 'recorded' },
              ]}
              disabled={!channelId}
            />
          </div>

          <div className="import-context__row import-context__row--course">
            <Select
              placeholder={channelId ? `选择${importType === 'live' ? '直播' : '录播'}课程` : '请先选择渠道'}
              className="import-context__course"
              value={courseId}
              onChange={(value: number) => { setCourseId(value); resetImportState(); }}
              showSearch
              optionFilterProp="label"
              disabled={!channelId}
              options={filteredCourses.map((course) => ({
                value: course.id,
                label: `${course.lesson_no || ''} ${course.name}`,
              }))}
            />

            <Upload
              beforeUpload={handleUpload}
              showUploadList={false}
              accept={importType === 'live' ? '.xlsx,.xls' : '.csv'}
            >
              <Button
                type="primary"
                icon={<UploadOutlined />}
                disabled={!channelId || !courseId || parsing}
                loading={parsing}
              >
                上传{importType === 'live' ? '直播 xlsx' : '录播 CSV'}
              </Button>
            </Upload>
          </div>
        </div>

        <div className="import-context-summary">
          <span>当前渠道：<strong>{selectedChannel?.name || '未选择'}</strong></span>
          <span>课程数量：<strong>{filteredCourses.length}</strong> 节</span>
          <span>导入类型：<strong>{importType === 'live' ? '直播数据' : '录播数据'}</strong></span>
        </div>

        {!channelId && (
          <Alert
            style={{ marginTop: 16 }}
            type="info"
            showIcon
            message="先选渠道"
            description="课程下拉会被渠道约束，只展示当前渠道内的直播课或录播课。"
          />
        )}

        {channelId && filteredCourses.length === 0 && (
          <Alert
            style={{ marginTop: 16 }}
            type="warning"
            showIcon
            message={`该渠道暂无${importType === 'live' ? '直播课' : '录播课'}`}
            description="请先到排课管理中为该渠道创建对应类型课程。"
          />
        )}

        {step === 2 && (
          <div className="page-stack" style={{ marginTop: 18 }}>
            <Alert
              type="success"
              showIcon
              message={`已解析 ${parsedRows.length} 条记录`}
              description="请确认匹配结果无误后再导入。"
            />
            <Table
              columns={importType === 'live' ? livePreviewColumns : recordedPreviewColumns}
              dataSource={parsedRows}
              rowKey={(record) => `${record.phone || record.name}-${record.last_play_time || record.total_sec || ''}`}
              size="small"
              pagination={{ pageSize: 10 }}
              scroll={{ x: 900 }}
            />
            <Space>
              <Button type="primary" onClick={handleConfirm} loading={confirming}>确认导入</Button>
              <Button onClick={resetImportState}>取消</Button>
            </Space>
          </div>
        )}
      </SurfaceCard>

      <SurfaceCard
        title={selectedChannel ? `${selectedChannel.name} · 导入历史` : '导入历史'}
        description={selectedChannel ? '删除某次导入会同步删除该批次产生的学习记录，课程和学员不会被删除。' : '请选择渠道后查看该渠道导入记录。'}
      >
        {channelId ? (
          <Table columns={logColumns} dataSource={logs} rowKey="id" size="small" />
        ) : (
          <Empty description="请选择渠道" />
        )}
      </SurfaceCard>

      <Modal
        title="删除这次导入的数据？"
        open={!!deleteTarget}
        okText="删除"
        cancelText="取消"
        okButtonProps={{ danger: true }}
        confirmLoading={deleting}
        onOk={handleDeleteLog}
        onCancel={() => {
          if (!deleting) setDeleteTarget(null);
        }}
      >
        <p>只会删除这次导入产生的学习记录和导入历史，不会删除课程或学员。</p>
      </Modal>
    </div>
  );
};

export default DataImport;
