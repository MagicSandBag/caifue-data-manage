import { useEffect, useState, useCallback } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Table, Button, Modal, Form, Input, Drawer, Descriptions, Tag, Space, Upload, Steps, Result, Statistic, Row, Col, Alert, Tabs, Select, Card } from 'antd';
import { PlusOutlined, UploadOutlined, ArrowLeftOutlined, MessageOutlined, InboxOutlined, CheckCircleOutlined, SyncOutlined, VideoCameraOutlined, PlayCircleOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getStudents, createStudent, updateStudent, deleteStudent, getStudentRecords, addStudentNote, previewStudents, importStudents } from '@/services/student';
import { getChannels } from '@/services/channel';
import { uploadFile, parseImport, confirmImport, parseRecordedImport, confirmRecordedImport, getChannelRecords, getImportLogs, deleteImportLog } from '@/services/dataImport';
import { getCourses, getChannelReport } from '@/services/course';
import { toastError, toastSuccess, toastWarning } from '@/utils/feedback';

const { Dragger } = Upload;

const EDITABLE_FIELDS = [
  { key: 'order_time', label: '下单时间' },
  { key: 'order_platform', label: '下单平台' },
  { key: 'influencer_nickname', label: '达人昵称' },
  { key: 'order_no', label: '订单编号' },
  { key: 'prize', label: '获得抽奖赠品' },
  { key: 'phone', label: '下单手机号', required: true },
  { key: 'account_no', label: '开户账号' },
  { key: 'parent_name', label: '家长称呼' },
  { key: 'teacher', label: '添加老师' },
  { key: 'order_remark', label: '订单备注', textarea: true },
  { key: 'phone_call_status', label: '电话沟通状态' },
  { key: 'refund_requested', label: '是否申请退款' },
  { key: 'retained', label: '是否挽留' },
  { key: 'refund_reason', label: '退款原因', textarea: true },
  { key: 'refund_time', label: '退款完成时间' },
  { key: 'course_revoked', label: '是否使课程失效' },
  { key: 'other_remark', label: '其他备注', textarea: true },
  { key: 'form_filled', label: '是否填表' },
  { key: 'confirmed_continue', label: '是否确认继续' },
  { key: 'shipping_content', label: '寄送内容' },
  { key: 'shipping_address', label: '邮寄地址', textarea: true },
];

type ImportStep = 'upload' | 'preview' | 'importing' | 'done';

const ChannelStudents = () => {
  const { channelId } = useParams<{ channelId: string }>();
  const navigate = useNavigate();
  const cid = Number(channelId);

  const [channelName, setChannelName] = useState('');
  const [activeTab, setActiveTab] = useState('students');

  // ─── 学员管理 state ───
  const [students, setStudents] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [searchText, setSearchText] = useState('');
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [currentStudent, setCurrentStudent] = useState<any>(null);
  const [records, setRecords] = useState<any[]>([]);
  const [noteInput, setNoteInput] = useState('');
  const [modalOpen, setModalOpen] = useState(false);
  const [editItem, setEditItem] = useState<any>(null);
  const [form] = Form.useForm();

  // ─── 学员导入 state ───
  const [importOpen, setImportOpen] = useState(false);
  const [importStep, setImportStep] = useState<ImportStep>('upload');
  const [importFile, setImportFile] = useState<File | null>(null);
  const [previewData, setPreviewData] = useState<any>(null);
  const [importResult, setImportResult] = useState<any>(null);

  // ─── 直播数据 state ───
  const [courses, setCourses] = useState<any[]>([]);
  const [liveCourseId, setLiveCourseId] = useState<number | null>(null);
  const [liveFileId, setLiveFileId] = useState('');
  const [liveParsedRows, setLiveParsedRows] = useState<any[]>([]);
  const [liveStep, setLiveStep] = useState(0); // 0=选课+上传, 1=预览, 2=导入中, 3=完成
  const [liveRecords, setLiveRecords] = useState<any[]>([]);
  const [liveLoading, setLiveLoading] = useState(false);
  const [liveStats, setLiveStats] = useState<any>(null);

  // ─── 录播数据 state ───
  const [recCourseId, setRecCourseId] = useState<number | null>(null);
  const [recParsedRows, setRecParsedRows] = useState<any[]>([]);
  const [recStep, setRecStep] = useState(0);
  const [, setRecFile] = useState<File | null>(null);
  const [recRecords, setRecRecords] = useState<any[]>([]);
  const [recLoading, setRecLoading] = useState(false);
  const [recStats, setRecStats] = useState<any>(null);

  // ─── 共用 ───
  const [importLogs, setImportLogs] = useState<any[]>([]);
  const [deleteLogTarget, setDeleteLogTarget] = useState<any | null>(null);
  const [deletingLog, setDeletingLog] = useState(false);

  // ─── 数据报表 state ───
  const [liveReportCourseId, setLiveReportCourseId] = useState<number | 'all' | undefined>('all');
  const [liveReportData, setLiveReportData] = useState<any>(null);
  const [liveReportLoading, setLiveReportLoading] = useState(false);
  const [recReportCourseId, setRecReportCourseId] = useState<number | 'all' | undefined>('all');
  const [recReportData, setRecReportData] = useState<any>(null);
  const [recReportLoading, setRecReportLoading] = useState(false);

  // ─── 数据加载 ───

  const loadStudents = async () => {
    setLoading(true);
    try {
      const res: any = await getStudents({ channel_id: cid, search: searchText || undefined });
      setStudents(Array.isArray(res) ? res : []);
    } finally { setLoading(false); }
  };

  const loadLiveRecords = async () => {
    setLiveLoading(true);
    try {
      const res: any = await getChannelRecords(cid, { type: 'live' });
      setLiveRecords(Array.isArray(res) ? res : []);
    } finally { setLiveLoading(false); }
  };

  const loadRecRecords = async () => {
    setRecLoading(true);
    try {
      const res: any = await getChannelRecords(cid, { type: 'recorded' });
      setRecRecords(Array.isArray(res) ? res : []);
    } finally { setRecLoading(false); }
  };

  const loadImportLogs = async () => {
    const res: any = await getImportLogs(undefined, cid);
    setImportLogs(Array.isArray(res) ? res : []);
  };

  useEffect(() => {
    setCourses([]);
    setLiveCourseId(null);
    setRecCourseId(null);
    setLiveReportCourseId('all');
    setRecReportCourseId('all');
    resetLiveImport();
    resetRecImport();
    getChannels().then((res: any) => {
      const ch = (Array.isArray(res) ? res : []).find((c: any) => c.id === cid);
      if (ch) setChannelName(ch.name);
    });
    getCourses({ channel_id: cid }).then((res: any) => setCourses(Array.isArray(res) ? res : []));
    loadStudents();
  }, [cid]);

  useEffect(() => {
    if (activeTab === 'live') { loadLiveRecords(); loadImportLogs(); }
    if (activeTab === 'recorded') { loadRecRecords(); loadImportLogs(); }
    if (activeTab === 'liveReport') {
      setLiveReportLoading(true);
      const params = liveReportCourseId && liveReportCourseId !== 'all' ? liveReportCourseId : undefined;
      getChannelReport(cid, params).then((res: any) => setLiveReportData(res)).finally(() => setLiveReportLoading(false));
    }
    if (activeTab === 'recReport') {
      setRecReportLoading(true);
      const params = recReportCourseId && recReportCourseId !== 'all' ? recReportCourseId : undefined;
      getChannelReport(cid, params).then((res: any) => setRecReportData(res)).finally(() => setRecReportLoading(false));
    }
  }, [activeTab, cid, liveReportCourseId, recReportCourseId]);

  // ─── 学员管理逻辑 ───

  const loadRecords = async (studentId: number) => {
    const data: any = await getStudentRecords(studentId);
    setRecords(Array.isArray(data) ? data : []);
  };

  const handleSubmit = async () => {
    try {
      const values = await form.validateFields();
      values.channel_id = cid;
      if (editItem) {
        const res = await updateStudent(editItem.id, values);
        toastSuccess(res, '学员更新成功');
      } else {
        const res = await createStudent(values);
        toastSuccess(res, '学员创建成功');
      }
      setModalOpen(false);
      form.resetFields();
      setEditItem(null);
      loadStudents();
    } catch (error: any) {
      toastError(error, editItem ? '学员更新失败' : '学员创建失败');
    }
  };

  const resetImport = () => {
    setImportStep('upload');
    setImportFile(null);
    setPreviewData(null);
    setImportResult(null);
  };

  const closeImport = () => {
    setImportOpen(false);
    resetImport();
  };

  const handleFileSelected = useCallback(async (file: File) => {
    setImportFile(file);
    setImportStep('preview');
    try {
      const res: any = await previewStudents(cid, file);
      setPreviewData(res);
      toastSuccess(res, `学员名单解析完成，共 ${res?.total_rows ?? 0} 条`);
    } catch (e: any) {
      toastError(e, '解析文件失败');
      setImportStep('upload');
    }
    return false;
  }, [cid]);

  const handleConfirmImport = async () => {
    if (!importFile) return;
    setImportStep('importing');
    try {
      const res: any = await importStudents(cid, importFile);
      setImportResult(res);
      setImportStep('done');
      toastSuccess(res, `学员导入完成，新增 ${res?.created_count ?? 0} 条，更新 ${res?.updated_count ?? 0} 条`);
      loadStudents();
    } catch (e: any) {
      toastError(e, '学员导入失败');
      setImportStep('preview');
    }
  };

  const handleAddNote = async () => {
    if (!currentStudent || !noteInput.trim()) return;
    try {
      const res = await addStudentNote(currentStudent.id, { content: noteInput.trim() });
      setNoteInput('');
      toastSuccess(res, '跟进记录已添加');
      loadRecords(currentStudent.id);
    } catch (error: any) {
      toastError(error, '跟进记录添加失败');
    }
  };

  const openDetail = (student: any) => {
    setCurrentStudent(student);
    loadRecords(student.id);
    setNoteInput('');
    setDrawerOpen(true);
  };

  // ─── 直播数据导入逻辑 ───

  const handleLiveUpload = async (file: File) => {
    if (!liveCourseId) { toastWarning('请先选择课程'); return false; }
    try {
      const res: any = await uploadFile(file);
      setLiveFileId(res.file_id);
      const parsed: any = await parseImport(res.file_id, liveCourseId, cid);
      setLiveParsedRows(parsed.rows || []);
      setLiveStats({
        raw_total: parsed.raw_total || parsed.rows?.length || 0,
        refunded: parsed.refunded || 0,
        delayed: parsed.delayed || 0,
        matched: parsed.matched || 0,
        new: parsed.new || 0,
      });
      setLiveStep(1);
      toastSuccess(parsed, `直播数据解析完成，共 ${parsed.rows?.length ?? 0} 条有效记录`);
    } catch (e: any) {
      toastError(e, '直播数据解析失败');
    }
    return false;
  };

  const handleLiveConfirm = async () => {
    setLiveStep(2);
    try {
      const res = await confirmImport(liveFileId, liveCourseId!, cid, liveParsedRows);
      toastSuccess(res, '直播数据导入成功');
      setLiveStep(3);
      loadLiveRecords();
      loadImportLogs();
    } catch (e: any) {
      toastError(e, '直播数据导入失败');
      setLiveStep(1);
    }
  };

  const resetLiveImport = () => {
    setLiveStep(0);
    setLiveFileId('');
    setLiveParsedRows([]);
    setLiveStats(null);
  };

  // ─── 录播数据导入逻辑 ───

  const handleRecUpload = async (file: File) => {
    if (!recCourseId) { toastWarning('请先选择课程'); return false; }
    setRecFile(file);
    try {
      const res: any = await parseRecordedImport(cid, recCourseId, file);
      setRecParsedRows(res.rows || []);
      setRecStats({
        raw_total: res.raw_total || res.rows?.length || 0,
        refunded: res.refunded || 0,
        delayed: res.delayed || 0,
        matched: res.matched || 0,
        new: res.new || 0,
      });
      setRecStep(1);
      toastSuccess(res, `录播数据解析完成，共 ${res.rows?.length ?? 0} 条有效记录`);
    } catch (e: any) {
      toastError(e, '录播数据解析失败');
    }
    return false;
  };

  const handleRecConfirm = async () => {
    setRecStep(2);
    try {
      const res = await confirmRecordedImport(cid, recCourseId!, recParsedRows);
      toastSuccess(res, '录播数据导入成功');
      setRecStep(3);
      loadRecRecords();
      loadImportLogs();
    } catch (e: any) {
      toastError(e, '录播数据导入失败');
      setRecStep(1);
    }
  };

  const resetRecImport = () => {
    setRecStep(0);
    setRecParsedRows([]);
    setRecFile(null);
    setRecStats(null);
  };

  const handleDeleteImportLog = async () => {
    if (!deleteLogTarget) return;
    setDeletingLog(true);
    try {
      const res: any = await deleteImportLog(deleteLogTarget.id);
      toastSuccess(res, `已删除 ${res?.deleted_records ?? 0} 条学习记录`);
      setDeleteLogTarget(null);
      loadImportLogs();
      if (activeTab === 'live') loadLiveRecords();
      if (activeTab === 'recorded') loadRecRecords();
    } catch (error: any) {
      toastError(error, '删除导入数据失败');
    } finally {
      setDeletingLog(false);
    }
  };

  // ─── 表格列定义 ───

  const studentColumns = [
    { title: '家长称呼', dataIndex: 'parent_name', key: 'parent_name', width: 120 },
    { title: '下单手机号', dataIndex: 'phone', key: 'phone', width: 130 },
    { title: '达人昵称', dataIndex: 'influencer_nickname', key: 'influencer_nickname', width: 100 },
    { title: '下单平台', dataIndex: 'order_platform', key: 'order_platform', width: 90 },
    { title: '添加老师', dataIndex: 'teacher', key: 'teacher', width: 100 },
    {
      title: '是否填表', dataIndex: 'form_filled', key: 'form_filled', width: 90,
      render: (v: string) => v === '是' ? <Tag color="green">是</Tag> : v ? <Tag>{v}</Tag> : '-',
    },
    {
      title: '是否退款', dataIndex: 'refund_requested', key: 'refund_requested', width: 90,
      render: (v: string) => v === '是' ? <Tag color="red">是</Tag> : v ? <Tag>{v}</Tag> : '-',
    },
    { title: '课程数', dataIndex: 'course_count', key: 'course_count', width: 80 },
    { title: '到课率', dataIndex: 'attend_rate', key: 'attend_rate', width: 80, render: (v: number) => v != null ? `${v}%` : '-' },
    {
      title: '操作', key: 'action', width: 150, fixed: 'right' as const,
      render: (_: any, record: any) => (
        <Space>
          <a onClick={() => openDetail(record)}>详情</a>
          <a onClick={() => { setEditItem(record); form.setFieldsValue(record); setModalOpen(true); }}>编辑</a>
          <a style={{ color: 'red' }} onClick={() => Modal.confirm({
            title: '确认删除该学员？',
            onOk: async () => {
              try {
                const res = await deleteStudent(record.id);
                toastSuccess(res, '学员已删除');
                loadStudents();
              } catch (error: any) {
                toastError(error, '学员删除失败');
                throw error;
              }
            },
          })}>删除</a>
        </Space>
      ),
    },
  ];

  const liveRecordColumns = [
    { title: '学生', dataIndex: 'student_name', width: 120 },
    { title: '手机号', dataIndex: 'student_phone', width: 130 },
    { title: '课程', dataIndex: 'course_name', width: 180 },
    { title: '停留(s)', dataIndex: 'stay_sec', width: 80 },
    { title: '累计(s)', dataIndex: 'total_sec', width: 80 },
    { title: '直播(s)', dataIndex: 'live_sec', width: 80 },
    { title: '回放(s)', dataIndex: 'replay_sec', width: 80 },
    { title: '评论', dataIndex: 'comments', width: 60 },
  ];

  const livePreviewColumns = [
    { title: '昵称', dataIndex: 'name', width: 120 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    { title: '停留(s)', dataIndex: 'stay_sec', width: 80 },
    { title: '累计(s)', dataIndex: 'total_sec', width: 80 },
    { title: '直播(s)', dataIndex: 'live_sec', width: 80 },
    { title: '回放(s)', dataIndex: 'replay_sec', width: 80 },
    {
      title: '匹配', dataIndex: 'match_status', width: 90,
      render: (s: string) => s === 'matched' ? <Tag color="green">已匹配</Tag> : <Tag color="blue">新学员</Tag>,
    },
  ];

  const recRecordColumns = [
    { title: '学生', dataIndex: 'student_name', width: 120 },
    { title: '手机号', dataIndex: 'student_phone', width: 130 },
    { title: '课程', dataIndex: 'course_name', width: 180 },
    {
      title: '播放进度', dataIndex: 'progress', width: 100,
      render: (v: number) => v != null ? <Tag color={v >= 90 ? 'green' : v >= 10 ? 'blue' : 'default'}>{v}%</Tag> : '-',
    },
    { title: '累计时长', dataIndex: 'total_sec', width: 100, render: (v: number) => fmt(v) },
    { title: '上次播放', dataIndex: 'last_play_time', width: 170 },
    { title: '状态', dataIndex: 'user_status', width: 80 },
  ];

  const recPreviewColumns = [
    { title: '昵称', dataIndex: 'name', width: 120 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    {
      title: '播放进度', dataIndex: 'progress', width: 90,
      render: (v: number) => v != null ? `${v}%` : '-',
    },
    { title: '观看时长', dataIndex: 'duration_text', width: 120 },
    { title: '上次播放', dataIndex: 'last_play_time', width: 170 },
    { title: '状态', dataIndex: 'completion_status', width: 80 },
    {
      title: '匹配', dataIndex: 'match_status', width: 90,
      render: (s: string) => s === 'matched' ? <Tag color="green">已匹配</Tag> : <Tag color="blue">新学员</Tag>,
    },
  ];

  const logColumns = [
    { title: '时间', dataIndex: 'imported_at', width: 180 },
    { title: '文件', dataIndex: 'filename', ellipsis: true },
    { title: '记录数', dataIndex: 'record_count', width: 80 },
    { title: '状态', dataIndex: 'status', width: 80, render: (s: string) => <Tag color={s === 'completed' ? 'green' : 'default'}>{s}</Tag> },
    {
      title: '操作', width: 80,
      render: (_: any, r: any) => r.status === 'completed' ? (
        <Button
          type="link"
          danger
          size="small"
          htmlType="button"
          onClick={(event) => {
            event.stopPropagation();
            setDeleteLogTarget(r);
          }}
        >
          删除
        </Button>
      ) : '-',
    },
  ];

  // ─── 学员导入预览列 ───
  const previewColumns = [
    { title: '#', dataIndex: 'row_index', width: 50 },
    { title: '家长称呼', dataIndex: 'parent_name', width: 120 },
    { title: '手机号', dataIndex: 'phone', width: 130 },
    { title: '达人昵称', dataIndex: 'influencer_nickname', width: 100 },
    { title: '平台', dataIndex: 'order_platform', width: 80 },
    { title: '老师', dataIndex: 'teacher', width: 80 },
    {
      title: '状态', dataIndex: 'match_status', width: 90,
      render: (s: string) => {
        if (s === 'new') return <Tag color="green">新增</Tag>;
        if (s === 'update') return <Tag color="blue">更新</Tag>;
        return <Tag color="default">跳过</Tag>;
      },
    },
  ];

  const importStepIndex = importStep === 'upload' ? 0 : importStep === 'preview' ? 1 : importStep === 'importing' ? 2 : 3;

  const importFooter = () => {
    if (importStep === 'upload') return null;
    if (importStep === 'preview') return (
      <Space>
        <Button onClick={() => { setImportStep('upload'); setImportFile(null); setPreviewData(null); }}>重新选择</Button>
        <Button type="primary" onClick={handleConfirmImport} disabled={!previewData || previewData.total_rows === 0}>
          确认导入
        </Button>
      </Space>
    );
    if (importStep === 'importing') return <Button disabled loading>导入中...</Button>;
    if (importStep === 'done') return <Button type="primary" onClick={closeImport}>完成</Button>;
    return null;
  };

  const fmt = (sec: number) => {
    if (!sec) return '-';
    const h = Math.floor(sec / 3600);
    const m = Math.floor((sec % 3600) / 60);
    const s = sec % 60;
    return h > 0 ? `${h}h${m}m${s}s` : m > 0 ? `${m}m${s}s` : `${s}s`;
  };

  // ─── 渲染 ───

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Channel"
        title={channelName || `渠道 ${cid}`}
        description="集中管理该渠道下的学员名单、直播与录播学习数据、导入历史和课程报表。"
        actions={<Button icon={<ArrowLeftOutlined />} onClick={() => navigate('/user-management')}>返回渠道列表</Button>}
      />

      <SurfaceCard compact>
        <Tabs activeKey={activeTab} onChange={setActiveTab} items={[
        {
          key: 'students',
          label: '学员管理',
          children: (
            <>
              <div className="toolbar" style={{ marginBottom: 16 }}>
                <div className="toolbar__left">
                  <Input.Search placeholder="搜索家长称呼/手机号" style={{ width: 260 }} value={searchText} onChange={e => setSearchText(e.target.value)} onSearch={loadStudents} />
                </div>
                <div className="toolbar__right">
                  <Button icon={<UploadOutlined />} onClick={() => { resetImport(); setImportOpen(true); }}>导入学员</Button>
                  <Button type="primary" icon={<PlusOutlined />} onClick={() => { setEditItem(null); form.resetFields(); setModalOpen(true); }}>新增学员</Button>
                </div>
              </div>
              <Table columns={studentColumns} dataSource={students} rowKey="id" loading={loading} scroll={{ x: 1200 }} pagination={{ pageSize: 20 }} />
            </>
          ),
        },
        {
          key: 'live',
          label: <span><VideoCameraOutlined /> 直播数据</span>,
          children: (
            <>
              <Card title="导入直播数据" size="small" style={{ marginBottom: 16 }}>
                {liveStep === 0 && (
                  <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Select placeholder="选择课程" style={{ width: 300 }} value={liveCourseId} onChange={setLiveCourseId}
                      options={courses.filter(c => c.type === 'live').map((c: any) => ({ value: c.id, label: `${c.lesson_no || ''} ${c.name}` }))} />
                    <Upload beforeUpload={handleLiveUpload} showUploadList={false} accept=".xlsx,.xls">
                      <Button type="primary" icon={<UploadOutlined />} disabled={!liveCourseId}>上传直播 xlsx</Button>
                    </Upload>
                  </div>
                )}
                {liveStep === 1 && (
                  <>
                    <Alert type="info" showIcon style={{ marginBottom: 12 }} message={
                      <div>
                        <div>总数据 <strong>{liveStats?.raw_total ?? liveParsedRows.length}</strong> 条</div>
                        {liveStats?.refunded > 0 && <div style={{ color: '#faad14' }}>剔除退款用户 <strong>{liveStats.refunded}</strong> 条（开课前已退款）</div>}
                        {liveStats?.delayed > 0 && <div style={{ color: '#faad14' }}>剔除延期学员 <strong>{liveStats.delayed}</strong> 条</div>}
                        <div>匹配学员 <strong style={{ color: '#52c41a' }}>{liveStats?.matched ?? liveParsedRows.length}</strong> 条，无匹配路人 <strong style={{ color: '#999' }}>{(liveStats?.raw_total ?? 0) - (liveStats?.matched ?? 0) - (liveStats?.refunded ?? 0) - (liveStats?.delayed ?? 0)}</strong> 条已剔除</div>
                        <div>实际导入 <strong>{liveParsedRows.length}</strong> 条</div>
                      </div>
                    } />
                    <Table columns={livePreviewColumns} dataSource={liveParsedRows} rowKey="name" size="small" pagination={{ pageSize: 10 }} />
                    <div style={{ marginTop: 12 }}>
                      <Button type="primary" onClick={handleLiveConfirm}>确认导入</Button>
                      <Button style={{ marginLeft: 8 }} onClick={resetLiveImport}>取消</Button>
                    </div>
                  </>
                )}
                {liveStep === 2 && <div style={{ textAlign: 'center', padding: 30 }}><SyncOutlined spin style={{ fontSize: 32 }} /><p>正在导入...</p></div>}
                {liveStep === 3 && <Result status="success" title="导入完成" extra={<Button onClick={resetLiveImport}>继续导入</Button>} />}
              </Card>

              <Card title="直播学习记录" size="small" style={{ marginBottom: 16 }}>
                <Table columns={liveRecordColumns} dataSource={liveRecords} rowKey="id" size="small" loading={liveLoading} pagination={{ pageSize: 15 }} />
              </Card>

              <Card title="导入历史" size="small">
                <Table columns={logColumns} dataSource={importLogs} rowKey="id" size="small" />
              </Card>
            </>
          ),
        },
        {
          key: 'recorded',
          label: <span><PlayCircleOutlined /> 录播数据</span>,
          children: (
            <>
              <Card title="导入录播数据" size="small" style={{ marginBottom: 16 }}>
                {recStep === 0 && (
                  <div style={{ display: 'flex', gap: 16, alignItems: 'center', flexWrap: 'wrap' }}>
                    <Select placeholder="选择课程" style={{ width: 300 }} value={recCourseId} onChange={setRecCourseId}
                      options={courses.filter(c => c.type === 'recorded').map((c: any) => ({ value: c.id, label: `${c.lesson_no || ''} ${c.name}` }))} />
                    <Upload beforeUpload={handleRecUpload} showUploadList={false} accept=".csv">
                      <Button type="primary" icon={<UploadOutlined />} disabled={!recCourseId}>上传录播 CSV</Button>
                    </Upload>
                  </div>
                )}
                {recStep === 1 && (
                  <>
                    <Alert type="info" showIcon style={{ marginBottom: 12 }} message={
                      <div>
                        <div>总数据 <strong>{recStats?.raw_total ?? recParsedRows.length}</strong> 条</div>
                        {recStats?.refunded > 0 && <div style={{ color: '#faad14' }}>剔除退款用户 <strong>{recStats.refunded}</strong> 条（开课前已退款）</div>}
                        {recStats?.delayed > 0 && <div style={{ color: '#faad14' }}>剔除延期学员 <strong>{recStats.delayed}</strong> 条</div>}
                        <div>匹配学员 <strong style={{ color: '#52c41a' }}>{recStats?.matched ?? recParsedRows.length}</strong> 条，无匹配路人 <strong style={{ color: '#999' }}>{(recStats?.raw_total ?? 0) - (recStats?.matched ?? 0) - (recStats?.refunded ?? 0) - (recStats?.delayed ?? 0)}</strong> 条已剔除</div>
                        <div>实际导入 <strong>{recParsedRows.length}</strong> 条</div>
                      </div>
                    } />
                    <Table columns={recPreviewColumns} dataSource={recParsedRows} rowKey="name" size="small" pagination={{ pageSize: 10 }} />
                    <div style={{ marginTop: 12 }}>
                      <Button type="primary" onClick={handleRecConfirm}>确认导入</Button>
                      <Button style={{ marginLeft: 8 }} onClick={resetRecImport}>取消</Button>
                    </div>
                  </>
                )}
                {recStep === 2 && <div style={{ textAlign: 'center', padding: 30 }}><SyncOutlined spin style={{ fontSize: 32 }} /><p>正在导入...</p></div>}
                {recStep === 3 && <Result status="success" title="导入完成" extra={<Button onClick={resetRecImport}>继续导入</Button>} />}
              </Card>

              <Card title="录播学习记录" size="small" style={{ marginBottom: 16 }}>
                <Table columns={recRecordColumns} dataSource={recRecords} rowKey="id" size="small" loading={recLoading} pagination={{ pageSize: 15 }} />
              </Card>

              <Card title="导入历史" size="small">
                <Table columns={logColumns} dataSource={importLogs} rowKey="id" size="small" />
              </Card>
            </>
          ),
        },
        {
          key: 'liveReport',
          label: <span><VideoCameraOutlined /> 直播报表</span>,
          children: (
            <>
              <div style={{ marginBottom: 16 }}>
                <Select
                  placeholder="选择直播课程"
                  style={{ width: 300 }}
                  value={liveReportCourseId}
                  onChange={setLiveReportCourseId}
                  options={[
                    { value: 'all', label: '全部直播课 - 汇总' },
                    ...courses.filter((c: any) => c.type === 'live').map((c: any) => ({ value: c.id, label: `${c.lesson_no || ''} ${c.name}` })),
                  ]}
                />
              </div>
              {liveReportLoading ? (
                <div style={{ textAlign: 'center', padding: 40 }}><SyncOutlined spin style={{ fontSize: 32 }} /></div>
              ) : liveReportData ? (
                liveReportData.scope === 'course' ? (
                  <Card title={`${liveReportData.course_name} - 直播数据`} size="small">
                    <Descriptions column={1} bordered size="small">
                      <Descriptions.Item label="开课日期">{liveReportData.live_date || '-'}</Descriptions.Item>
                      <Descriptions.Item label="应到人数">{liveReportData.expected}</Descriptions.Item>
                      <Descriptions.Item label="直播实时到课人数">{liveReportData.live_attended}</Descriptions.Item>
                      <Descriptions.Item label="直播实时到课率">{liveReportData.attend_rate}%</Descriptions.Item>
                      <Descriptions.Item label="直播总时长">{liveReportData.live_total_duration_fmt}</Descriptions.Item>
                      <Descriptions.Item label="直播平均停留时长">{liveReportData.avg_stay_fmt}</Descriptions.Item>
                      <Descriptions.Item label="直播听满30分钟人数">{liveReportData.live_30}</Descriptions.Item>
                      <Descriptions.Item label="直播听满60分钟人数">{liveReportData.live_60}</Descriptions.Item>
                      <Descriptions.Item label="直播实时完听率">{liveReportData.complete_rate}%</Descriptions.Item>
                      <Descriptions.Item label="直播互动人数">{liveReportData.interactive}</Descriptions.Item>
                      <Descriptions.Item label="累计回放观看人数">{liveReportData.replay_watchers}</Descriptions.Item>
                      <Descriptions.Item label="回放完听人数">{liveReportData.replay_complete}</Descriptions.Item>
                      <Descriptions.Item label="回放完听率">{liveReportData.replay_complete_rate}%</Descriptions.Item>
                      <Descriptions.Item label="直播+回放总到课率">{liveReportData.total_attend_rate}%</Descriptions.Item>
                      <Descriptions.Item label="直播+回放总完课率">{liveReportData.total_complete_rate}%</Descriptions.Item>
                      <Descriptions.Item label="当前未学习人数">{liveReportData.no_study}</Descriptions.Item>
                    </Descriptions>
                  </Card>
                ) : (
                  liveReportData.live_summary ? (
                    <Card title={`直播课汇总（${liveReportData.live_summary.course_count} 门）`} size="small">
                      <Descriptions column={2} bordered size="small">
                        <Descriptions.Item label="累计应到人次">{liveReportData.live_summary.expected}</Descriptions.Item>
                        <Descriptions.Item label="累计实到人次">{liveReportData.live_summary.live_attended}</Descriptions.Item>
                        <Descriptions.Item label="平均到课率">{liveReportData.live_summary.attend_rate}%</Descriptions.Item>
                        <Descriptions.Item label="直播总时长">{liveReportData.live_summary.live_total_duration_fmt}</Descriptions.Item>
                        <Descriptions.Item label="平均停留时长">{liveReportData.live_summary.avg_stay_fmt}</Descriptions.Item>
                        <Descriptions.Item label="听满30分钟人次">{liveReportData.live_summary.live_30}</Descriptions.Item>
                        <Descriptions.Item label="听满60分钟人次">{liveReportData.live_summary.live_60}</Descriptions.Item>
                        <Descriptions.Item label="完听率">{liveReportData.live_summary.complete_rate}%</Descriptions.Item>
                        <Descriptions.Item label="互动人次">{liveReportData.live_summary.interactive}</Descriptions.Item>
                        <Descriptions.Item label="回放观看人次">{liveReportData.live_summary.replay_watchers}</Descriptions.Item>
                        <Descriptions.Item label="回放完听人次">{liveReportData.live_summary.replay_complete}</Descriptions.Item>
                        <Descriptions.Item label="回放完听率">{liveReportData.live_summary.replay_complete_rate}%</Descriptions.Item>
                        <Descriptions.Item label="总到课率">{liveReportData.live_summary.total_attend_rate}%</Descriptions.Item>
                        <Descriptions.Item label="总完课率">{liveReportData.live_summary.total_complete_rate}%</Descriptions.Item>
                        <Descriptions.Item label="未学习人数">
                          <span style={{ color: liveReportData.live_summary.no_study > 0 ? '#ff4d4f' : undefined }}>{liveReportData.live_summary.no_study} 人</span>
                        </Descriptions.Item>
                      </Descriptions>
                    </Card>
                  ) : (
                    <Card size="small"><div style={{ textAlign: 'center', padding: 40, color: '#999' }}>暂无直播课数据</div></Card>
                  )
                )
              ) : (
                <Card size="small"><div style={{ textAlign: 'center', padding: 40, color: '#999' }}>请选择课程查看报表数据</div></Card>
              )}
            </>
          ),
        },
        {
          key: 'recReport',
          label: <span><PlayCircleOutlined /> 录播报表</span>,
          children: (
            <>
              <div style={{ marginBottom: 16 }}>
                <Select
                  placeholder="选择录播课程"
                  style={{ width: 300 }}
                  value={recReportCourseId}
                  onChange={setRecReportCourseId}
                  options={[
                    { value: 'all', label: '全部录播课 - 汇总' },
                    ...courses.filter((c: any) => c.type === 'recorded').map((c: any) => ({ value: c.id, label: `${c.lesson_no || ''} ${c.name}` })),
                  ]}
                />
              </div>
              {recReportLoading ? (
                <div style={{ textAlign: 'center', padding: 40 }}><SyncOutlined spin style={{ fontSize: 32 }} /></div>
              ) : recReportData ? (
                recReportData.scope === 'course' ? (
                  <Card title={`${recReportData.course_name} - 录播数据`} size="small">
                    <Descriptions column={1} bordered size="small">
                      <Descriptions.Item label="应到人数">{recReportData.expected}</Descriptions.Item>
                      <Descriptions.Item label="到课人数（进度≥10%）">{recReportData.attend_count} 人</Descriptions.Item>
                      <Descriptions.Item label="到课率">{recReportData.attend_rate}%</Descriptions.Item>
                      <Descriptions.Item label="完课人数（进度≥90%）">{recReportData.complete_count} 人</Descriptions.Item>
                      <Descriptions.Item label="完课率">{recReportData.complete_rate}%</Descriptions.Item>
                      <Descriptions.Item label="平均观看进度">{recReportData.avg_progress}%</Descriptions.Item>
                      <Descriptions.Item label="平均观看时长">{recReportData.avg_watch_fmt}</Descriptions.Item>
                      <Descriptions.Item label="停留人数（进行中）">{recReportData.staying_count} 人</Descriptions.Item>
                      <Descriptions.Item label="未学习人数">
                        <span style={{ color: recReportData.no_study_count > 0 ? '#ff4d4f' : undefined }}>{recReportData.no_study_count} 人</span>
                      </Descriptions.Item>
                    </Descriptions>
                  </Card>
                ) : (
                  recReportData.recorded_summary ? (
                    <Card title={`录播课汇总（${recReportData.recorded_summary.course_count} 门）`} size="small">
                      <Descriptions column={2} bordered size="small">
                        <Descriptions.Item label="累计应到人次">{recReportData.recorded_summary.expected}</Descriptions.Item>
                        <Descriptions.Item label="到课人次（进度≥10%）">{recReportData.recorded_summary.attend_count}</Descriptions.Item>
                        <Descriptions.Item label="到课率">{recReportData.recorded_summary.attend_rate}%</Descriptions.Item>
                        <Descriptions.Item label="完课人次（进度≥90%）">{recReportData.recorded_summary.complete_count}</Descriptions.Item>
                        <Descriptions.Item label="完课率">{recReportData.recorded_summary.complete_rate}%</Descriptions.Item>
                        <Descriptions.Item label="平均观看进度">{recReportData.recorded_summary.avg_progress}%</Descriptions.Item>
                        <Descriptions.Item label="平均观看时长">{recReportData.recorded_summary.avg_watch_fmt}</Descriptions.Item>
                        <Descriptions.Item label="停留人次（进行中）">{recReportData.recorded_summary.staying_count}</Descriptions.Item>
                        <Descriptions.Item label="未学习人数">
                          <span style={{ color: recReportData.recorded_summary.no_study_count > 0 ? '#ff4d4f' : undefined }}>{recReportData.recorded_summary.no_study_count} 人</span>
                        </Descriptions.Item>
                      </Descriptions>
                    </Card>
                  ) : (
                    <Card size="small"><div style={{ textAlign: 'center', padding: 40, color: '#999' }}>暂无录播课数据</div></Card>
                  )
                )
              ) : (
                <Card size="small"><div style={{ textAlign: 'center', padding: 40, color: '#999' }}>请选择课程查看报表数据</div></Card>
              )}
            </>
          ),
        },
        ]} />
      </SurfaceCard>

      {/* 学员详情抽屉 */}
      <Drawer title={currentStudent?.parent_name || '学员详情'} open={drawerOpen} onClose={() => setDrawerOpen(false)} width={720}>
        {currentStudent && (
          <>
            <Descriptions column={2} bordered size="small" title="下单信息">
              {EDITABLE_FIELDS.map(f => (
                <Descriptions.Item key={f.key} label={f.label}>
                  {currentStudent[f.key] || '-'}
                </Descriptions.Item>
              ))}
            </Descriptions>
            <h4 style={{ marginTop: 24, marginBottom: 8 }}>课程学习记录</h4>
            <Table
              columns={[
                { title: '课程', dataIndex: 'course_name' },
                { title: '类型', dataIndex: 'course_type', render: (v: string) => v === 'recorded' ? '录播' : '直播' },
                { title: '开课日期', dataIndex: 'live_date' },
                { title: '停留(s)', dataIndex: 'stay_sec' },
                { title: '累计(s)', dataIndex: 'total_sec' },
                { title: '回放(s)', dataIndex: 'replay_sec' },
                {
                  title: '进度', dataIndex: 'progress',
                  render: (v: number, r: any) => r.course_type === 'recorded' ? (v != null ? `${v}%` : '-') : '-',
                },
                { title: '上次播放', dataIndex: 'last_play_time' },
                { title: '评论', dataIndex: 'comments' },
              ]}
              dataSource={records} rowKey="course_name" size="small" pagination={false}
            />
            <h4 style={{ marginTop: 24, marginBottom: 8 }}><MessageOutlined /> 跟进记录</h4>
            <Input.TextArea rows={2} value={noteInput} onChange={e => setNoteInput(e.target.value)} placeholder="输入跟进内容..." style={{ marginBottom: 8 }} />
            <Button size="small" type="primary" onClick={handleAddNote} disabled={!noteInput.trim()}>添加</Button>
          </>
        )}
      </Drawer>

      {/* 新增/编辑学员弹窗 */}
      <Modal title={editItem ? '编辑学员' : '新增学员'} open={modalOpen} onOk={handleSubmit} onCancel={() => setModalOpen(false)} width={640}>
        <Form form={form} layout="vertical">
          {EDITABLE_FIELDS.map(f => (
            <Form.Item key={f.key} name={f.key} label={f.label} rules={f.required ? [{ required: true, message: `请输入${f.label}` }] : undefined}>
              {f.textarea ? <Input.TextArea rows={2} /> : <Input />}
            </Form.Item>
          ))}
        </Form>
      </Modal>

      <Modal
        title="删除这次导入的数据？"
        open={!!deleteLogTarget}
        okText="删除"
        cancelText="取消"
        okButtonProps={{ danger: true }}
        confirmLoading={deletingLog}
        onOk={handleDeleteImportLog}
        onCancel={() => {
          if (!deletingLog) setDeleteLogTarget(null);
        }}
      >
        <p>只会删除这次导入产生的学习记录和导入历史，不会删除课程或学员。</p>
      </Modal>

      {/* 导入学员弹窗 */}
      <Modal
        title="导入学员"
        open={importOpen}
        onCancel={importStep === 'importing' ? undefined : closeImport}
        footer={importFooter()}
        width={800}
        maskClosable={false}
        closable={importStep !== 'importing'}
      >
        <Steps current={importStepIndex} size="small" style={{ marginBottom: 24 }} items={[
          { title: '上传文件' },
          { title: '数据预览' },
          { title: '导入中' },
          { title: '完成' },
        ]} />

        {importStep === 'upload' && (
          <>
            <Alert type="info" showIcon message="上传学员名单 xlsx 文件，系统将自动解析所有字段。重复手机号会覆盖更新已有数据。" style={{ marginBottom: 16 }} />
            <Dragger
              accept=".xlsx,.xls"
              showUploadList={false}
              beforeUpload={(file) => { handleFileSelected(file); return false; }}
              multiple={false}
              style={{ padding: '40px 20px' }}
            >
              <p style={{ fontSize: 48, color: '#1890ff', marginBottom: 12 }}><InboxOutlined /></p>
              <p style={{ fontSize: 16, color: '#333' }}>点击或拖拽 Excel 文件到此处上传</p>
              <p style={{ color: '#999' }}>支持 .xlsx / .xls 格式</p>
            </Dragger>
          </>
        )}

        {importStep === 'preview' && !previewData && (
          <div style={{ textAlign: 'center', padding: 40 }}><SyncOutlined spin style={{ fontSize: 32, color: '#1890ff' }} /><p style={{ marginTop: 16 }}>正在解析文件...</p></div>
        )}

        {importStep === 'preview' && previewData && (
          <>
            <Row gutter={16} style={{ marginBottom: 16 }}>
              <Col span={6}><Statistic title="文件名" valueStyle={{ fontSize: 14 }} value={previewData.filename} /></Col>
              <Col span={6}><Statistic title="总记录数" value={previewData.total_rows} /></Col>
              <Col span={6}><Statistic title="新增" value={previewData.new_count} valueStyle={{ color: '#52c41a' }} /></Col>
              <Col span={6}><Statistic title="更新" value={previewData.update_count} valueStyle={{ color: '#1890ff' }} /></Col>
            </Row>
            {previewData.skip_count > 0 && (
              <Alert type="warning" showIcon message={`${previewData.skip_count} 条记录因缺少手机号和姓名将被跳过`} style={{ marginBottom: 12 }} />
            )}
            <Table
              columns={previewColumns}
              dataSource={previewData.preview_rows}
              rowKey="row_index"
              size="small"
              pagination={{ pageSize: 10 }}
              scroll={{ y: 300 }}
            />
          </>
        )}

        {importStep === 'importing' && (
          <div style={{ textAlign: 'center', padding: 60 }}>
            <SyncOutlined spin style={{ fontSize: 48, color: '#1890ff' }} />
            <p style={{ fontSize: 16, marginTop: 24 }}>正在导入数据，请稍候...</p>
          </div>
        )}

        {importStep === 'done' && importResult && (
          <Result
            status="success"
            icon={<CheckCircleOutlined />}
            title="导入完成"
            subTitle={
              <Row gutter={24} justify="center" style={{ marginTop: 16 }}>
                <Col><Statistic title="总计" value={importResult.total} /></Col>
                <Col><Statistic title="新增" value={importResult.created_count} valueStyle={{ color: '#52c41a' }} /></Col>
                <Col><Statistic title="更新" value={importResult.updated_count} valueStyle={{ color: '#1890ff' }} /></Col>
              </Row>
            }
          />
        )}
      </Modal>
    </div>
  );
};

export default ChannelStudents;
