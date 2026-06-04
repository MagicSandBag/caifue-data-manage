import React, { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { Button, Empty, Modal, Progress, Segmented, Select, Space, Table, Tag, Tooltip, Typography } from 'antd';
import {
  BookOutlined,
  DownloadOutlined,
  EyeOutlined,
  FileSearchOutlined,
  PlayCircleOutlined,
  ReadOutlined,
  ReloadOutlined,
  RobotOutlined,
  SendOutlined,
  VideoCameraOutlined,
} from '@ant-design/icons';
import MarkdownRender from '@/components/MarkdownRender';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getChannels } from '@/services/channel';
import { getCourses } from '@/services/course';
import { generateReport, getReports, getReport, retryReport, pushReportToFeishu } from '@/services/report';
import { getPromptTemplates } from '@/services/settings';
import { getFeedbackMessage, toastError, toastLoading, toastSuccess, toastWarning } from '@/utils/feedback';

const { Paragraph } = Typography;

type ReportMode = 'overall' | 'single_course';
type OverallKind = 'all' | 'live' | 'recorded';
type CourseType = 'live' | 'recorded';

interface ChannelOption {
  id: number;
  name: string;
  student_count?: number;
  type?: string;
}

interface CourseOption {
  id: number;
  name: string;
  type: CourseType | string;
  lesson_no?: string;
  live_date?: string;
  data_status?: string;
}

const scopeLabels: Record<string, string> = {
  single_course: '单课学情',
  overall: '综合学情',
  student: '学员报告',
};

const statusMap: Record<string, { color: string; label: string }> = {
  generating: { color: 'processing', label: '生成中' },
  completed: { color: 'success', label: '已完成' },
  failed: { color: 'error', label: '生成失败' },
};

const overallOptions: Array<{
  key: OverallKind;
  title: string;
  description: string;
  icon: React.ReactNode;
}> = [
  {
    key: 'all',
    title: '大综合',
    description: '直播课、录播课与渠道整体学习表现一起分析。',
    icon: <FileSearchOutlined />,
  },
  {
    key: 'live',
    title: '所有直播课',
    description: '只汇总该渠道内直播课到课、停留、回放与互动。',
    icon: <VideoCameraOutlined />,
  },
  {
    key: 'recorded',
    title: '所有录播课',
    description: '只汇总该渠道内录播课进度、完课和未学习情况。',
    icon: <PlayCircleOutlined />,
  },
];

const courseTypeMeta: Record<CourseType, { label: string; icon: React.ReactNode; empty: string }> = {
  live: { label: '直播课', icon: <VideoCameraOutlined />, empty: '当前渠道暂无直播课' },
  recorded: { label: '录播课', icon: <PlayCircleOutlined />, empty: '当前渠道暂无录播课' },
};

const Reports: React.FC = () => {
  const [channels, setChannels] = useState<ChannelOption[]>([]);
  const [courses, setCourses] = useState<CourseOption[]>([]);
  const [templates, setTemplates] = useState<any[]>([]);
  const [reports, setReports] = useState<any[]>([]);
  const [loading, setLoading] = useState(false);
  const [generating, setGenerating] = useState(false);
  const [pushingReportId, setPushingReportId] = useState<number | null>(null);
  const [retryingReportId, setRetryingReportId] = useState<number | null>(null);

  const [channelId, setChannelId] = useState<number | undefined>(undefined);
  const [mode, setMode] = useState<ReportMode>('overall');
  const [overallKind, setOverallKind] = useState<OverallKind>('all');
  const [courseType, setCourseType] = useState<CourseType>('live');
  const [courseId, setCourseId] = useState<number | undefined>(undefined);
  const [templateId, setTemplateId] = useState<number | undefined>(undefined);
  const [reportChannelFilter, setReportChannelFilter] = useState<number | 'all'>('all');

  const [viewReport, setViewReport] = useState<any>(null);
  const [viewOpen, setViewOpen] = useState(false);
  const [errorReport, setErrorReport] = useState<any>(null);

  const pollRef = useRef<ReturnType<typeof setInterval> | null>(null);

  const selectedChannel = channels.find((channel) => channel.id === channelId);
  const filteredCourses = courses.filter((course) => course.type === courseType);
  const selectedCourse = filteredCourses.find((course) => course.id === courseId);
  const activeScope = mode === 'single_course' ? 'single_course' : 'overall';
  const matchingTemplates = templates.filter((template) => !template.type || template.type === activeScope);
  const channelNameById = useMemo(
    () => new Map(channels.map((channel) => [channel.id, channel.name])),
    [channels],
  );
  const getReportChannelName = useCallback((record: any) => {
    if (record.channel_name) return record.channel_name;
    if (record.channel_id) return channelNameById.get(record.channel_id) || `渠道 ${record.channel_id}`;
    return '未记录';
  }, [channelNameById]);
  const filteredReports = useMemo(() => {
    if (reportChannelFilter === 'all') return reports;
    return reports.filter((report) => report.channel_id === reportChannelFilter);
  }, [reportChannelFilter, reports]);

  const loadReports = useCallback(async () => {
    setLoading(true);
    try {
      const res: unknown = await getReports();
      setReports(Array.isArray(res) ? res : []);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    getChannels().then((res: unknown) => setChannels(Array.isArray(res) ? (res as ChannelOption[]) : []));
    getPromptTemplates().then((res: unknown) => setTemplates(Array.isArray(res) ? res : []));
    loadReports();
  }, [loadReports]);

  useEffect(() => {
    if (!channelId) {
      setCourses([]);
      setCourseId(undefined);
      return;
    }
    getCourses({ channel_id: channelId }).then((res: unknown) => {
      const list = Array.isArray(res) ? (res as CourseOption[]) : [];
      setCourses(list);
      setCourseId(undefined);
    });
  }, [channelId]);

  useEffect(() => {
    setCourseId(undefined);
  }, [courseType, mode]);

  useEffect(() => {
    const hasGenerating = reports.some((report) => report.status === 'generating');
    if (hasGenerating) {
      if (!pollRef.current) {
        pollRef.current = setInterval(() => {
          getReports().then((res: unknown) => {
            const list = Array.isArray(res) ? res : [];
            setReports(list);
            if (!list.some((report: any) => report.status === 'generating') && pollRef.current) {
              clearInterval(pollRef.current);
              pollRef.current = null;
            }
          });
        }, 3000);
      }
    } else if (pollRef.current) {
      clearInterval(pollRef.current);
      pollRef.current = null;
    }
    return () => {
      if (pollRef.current) {
        clearInterval(pollRef.current);
        pollRef.current = null;
      }
    };
  }, [reports]);

  const reportPreview = useMemo(() => {
    if (!selectedChannel) {
      return {
        title: '先选择渠道',
        description: '报告会被限制在当前渠道内，避免跨渠道课程混在一起。',
      };
    }
    if (mode === 'overall') {
      const option = overallOptions.find((item) => item.key === overallKind);
      return {
        title: `${selectedChannel.name} · ${option?.title || '综合报告'}`,
        description: option?.description || '',
      };
    }
    return {
      title: `${selectedChannel.name} · ${courseTypeMeta[courseType].label}`,
      description: selectedCourse ? `将生成《${selectedCourse.name}》单课学情报告。` : '先选择课程，再生成单课报告。',
    };
  }, [courseType, mode, overallKind, selectedChannel, selectedCourse]);

  const handleGenerate = async () => {
    if (!channelId) {
      toastWarning('请先选择渠道');
      return;
    }
    if (mode === 'single_course' && !courseId) {
      toastWarning(`请先选择${courseTypeMeta[courseType].label}`);
      return;
    }

    const payload = {
      scope: activeScope,
      channel_id: channelId,
      report_type: mode === 'overall' ? `overall_${overallKind}` : `single_${courseType}`,
      course_type: mode === 'overall' ? (overallKind === 'all' ? undefined : overallKind) : courseType,
      course_id: mode === 'single_course' ? courseId : undefined,
      prompt_template_id: templateId,
    };

    setGenerating(true);
    try {
      const res = await generateReport(payload);
      toastSuccess(res, '学情报告已提交，正在生成中...');
      await loadReports();
    } catch (error: any) {
      toastError(error, '学情报告提交失败');
    }
    setGenerating(false);
  };

  const handleView = async (record: any) => {
    if (record.status !== 'completed') return;
    try {
      const res: unknown = await getReport(record.id);
      setViewReport(res);
      setViewOpen(true);
    } catch (error: any) {
      toastError(error, '加载报告失败');
    }
  };

  const handleShowError = async (record: any) => {
    try {
      const latest: any = await getReport(record.id);
      setErrorReport(latest);
    } catch {
      setErrorReport(record);
    }
  };

  const handleDownload = (record: any) => {
    const url = `/api/reports/${record.id}/download?format=md`;
    const link = document.createElement('a');
    link.href = url;
    link.download = `${record.title}.md`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
  };

  const handleRetry = async (record: any) => {
    setRetryingReportId(record.id);
    try {
      const res = await retryReport(record.id);
      toastSuccess(res, '已重新提交生成任务');
      setErrorReport(null);
      await loadReports();
    } catch (error: any) {
      toastError(error, '重新生成失败');
    } finally {
      setRetryingReportId(null);
    }
  };

  const handlePushFeishu = async (record: any) => {
    setPushingReportId(record.id);
    const hideLoading = toastLoading('正在同步到飞书...');
    try {
      const res: any = await pushReportToFeishu(record.id);
      hideLoading();
      if (res?.success === false) {
        toastError(res, '同步飞书失败');
        return;
      }
      const folderNote = res?.folder_token ? '，已创建到配置的目标文件夹' : '';
      const successMessage = getFeedbackMessage(res, `同步飞书成功${folderNote}`);
      if (res?.url) {
        toastSuccess({ message: `${successMessage}，文档已创建` }, `同步飞书成功${folderNote}`);
      } else {
        toastSuccess(res, `同步飞书成功${folderNote}：${res?.document_id || record.title}`);
      }
    } catch (error: any) {
      hideLoading();
      toastError(error, '同步飞书失败，请检查飞书配置、目标文件夹 token 和应用权限');
    } finally {
      setPushingReportId(null);
    }
  };

  const columns = [
    {
      title: '标题',
      dataIndex: 'title',
      key: 'title',
      ellipsis: true,
      width: 300,
    },
    {
      title: '类型',
      dataIndex: 'scope',
      key: 'scope',
      width: 110,
      render: (type: string) => scopeLabels[type] || type,
    },
    {
      title: '渠道',
      dataIndex: 'channel_name',
      key: 'channel_name',
      ellipsis: true,
      width: 150,
      render: (_: string, record: any) => getReportChannelName(record),
    },
    {
      title: '状态',
      dataIndex: 'status',
      key: 'status',
      width: 190,
      render: (status: string) => {
        const info = statusMap[status] || { color: 'default', label: status };
        if (status === 'generating') {
          return (
            <Space>
              <Progress percent={100} size="small" status="active" style={{ width: 76 }} showInfo={false} />
              <Tag color={info.color}>{info.label}</Tag>
            </Space>
          );
        }
        return <Tag color={info.color}>{info.label}</Tag>;
      },
    },
    {
      title: '创建时间',
      dataIndex: 'created_at',
      key: 'created_at',
      width: 180,
    },
    {
      title: '操作',
      key: 'action',
      width: 270,
      render: (_: any, record: any) => (
        <Space>
          {record.status === 'completed' && (
            <>
              <Tooltip title="查看报告">
                <Button type="link" size="small" icon={<EyeOutlined />} onClick={() => handleView(record)}>查看</Button>
              </Tooltip>
              <Tooltip title="下载 Markdown">
                <Button type="link" size="small" icon={<DownloadOutlined />} onClick={() => handleDownload(record)}>下载</Button>
              </Tooltip>
              <Tooltip title="推送为飞书云文档">
                <Button
                  type="link"
                  size="small"
                  icon={<SendOutlined />}
                  loading={pushingReportId === record.id}
                  onClick={() => handlePushFeishu(record)}
                >
                  同步飞书
                </Button>
              </Tooltip>
            </>
          )}
          {record.status === 'failed' && (
            <>
              <Button type="link" danger size="small" onClick={() => handleShowError(record)}>
                查看原因
              </Button>
              <Button
                type="link"
                size="small"
                icon={<ReloadOutlined />}
                loading={retryingReportId === record.id}
                onClick={() => handleRetry(record)}
              >
                再次生成
              </Button>
            </>
          )}
        </Space>
      ),
    },
  ];

  return (
    <div className="page-stack reports-page">
      <PageHeader
        eyebrow="Learning Reports"
        title="学情报告"
        description="先约束渠道，再选择综合范围或单课课程，让报告和运营动作天然落到具体渠道。"
        actions={<Button icon={<ReloadOutlined />} onClick={loadReports}>刷新列表</Button>}
      />

      <SurfaceCard
        title="学情报告工作台"
        description="第一层选择渠道；第二层选择综合或单课；第三层再限定直播课、录播课或具体课程。"
        extra={<RobotOutlined style={{ color: '#14b8a6', fontSize: 22 }} />}
      >
        <div className="report-workbench">
          <div className="report-context-panel">
            <div className="report-field">
              <span>1 选择渠道</span>
              <Select
                placeholder="先选择渠道"
                value={channelId}
                onChange={setChannelId}
                showSearch
                optionFilterProp="label"
                options={channels.map((channel) => ({
                  value: channel.id,
                    label: `${channel.name}${channel.student_count != null ? ` · 在读 ${channel.student_count}人` : ''}`,
                }))}
              />
            </div>
            <div className="report-scope-card">
              <ReadOutlined />
              <div>
                <strong>{reportPreview.title}</strong>
                <p>{reportPreview.description}</p>
              </div>
            </div>
            <div className="report-context-summary">
              <span>渠道：<strong>{selectedChannel?.name || '未选择'}</strong></span>
              <span>课程：<strong>{courses.length}</strong></span>
              <span>直播：<strong>{courses.filter((course) => course.type === 'live').length}</strong></span>
              <span>录播：<strong>{courses.filter((course) => course.type === 'recorded').length}</strong></span>
            </div>
          </div>

          <div className="report-builder-panel">
            <div className="report-field">
              <span>2 选择报告类型</span>
              <Segmented
                block
                value={mode}
                onChange={(value) => setMode(value as ReportMode)}
                options={[
                  { label: '综合报告', value: 'overall' },
                  { label: '单课报告', value: 'single_course' },
                ]}
              />
            </div>

            {mode === 'overall' ? (
              <div className="report-option-grid">
                {overallOptions.map((option) => (
                  <button
                    key={option.key}
                    type="button"
                    className={['report-option-card', overallKind === option.key ? 'is-active' : ''].join(' ')}
                    onClick={() => setOverallKind(option.key)}
                    disabled={!channelId}
                  >
                    <span className="report-option-card__icon">{option.icon}</span>
                    <strong>{option.title}</strong>
                    <small>{option.description}</small>
                  </button>
                ))}
              </div>
            ) : (
              <div className="report-single-course">
                <div className="report-course-type">
                  <span>课程类型</span>
                  <Segmented
                    value={courseType}
                    onChange={(value) => setCourseType(value as CourseType)}
                    options={[
                      { label: '直播课', value: 'live', icon: <VideoCameraOutlined /> },
                      { label: '录播课', value: 'recorded', icon: <PlayCircleOutlined /> },
                    ]}
                  />
                </div>
                <div className="report-course-picker">
                  <span>3 选择课程</span>
                  <Select
                    placeholder={`选择${courseTypeMeta[courseType].label}`}
                    value={courseId}
                    onChange={setCourseId}
                    showSearch
                    allowClear
                    optionFilterProp="label"
                    disabled={!channelId}
                    notFoundContent={channelId ? courseTypeMeta[courseType].empty : '完成第 1 步后显示该渠道课程'}
                    options={filteredCourses.map((course) => ({
                      value: course.id,
                      label: `${course.lesson_no ? `${course.lesson_no} · ` : ''}${course.name}${course.data_status ? ` · ${course.data_status}` : ''}`,
                    }))}
                  />
                  {!channelId && <small>先在左侧完成第 1 步，这里会显示该渠道内的课程。</small>}
                </div>
              </div>
            )}

            <div className="report-submit-row">
              <Select
                placeholder="提示词模板（可选）"
                value={templateId}
                onChange={setTemplateId}
                allowClear
                options={matchingTemplates.map((template: any) => ({ value: template.id, label: template.name }))}
              />
              <Button type="primary" icon={<BookOutlined />} loading={generating} onClick={handleGenerate}>
                生成学情报告
              </Button>
            </div>
          </div>
        </div>
      </SurfaceCard>

      <SurfaceCard
        title="报告列表"
        description="按渠道管理生成过的报告，查看生成状态、阅读报告或下载 Markdown 文件。"
        extra={(
          <Select
            value={reportChannelFilter}
            onChange={setReportChannelFilter}
            style={{ width: 180 }}
            options={[
              { value: 'all', label: '全部渠道' },
              ...channels.map((channel) => ({ value: channel.id, label: channel.name })),
            ]}
          />
        )}
      >
        <Table
          columns={columns}
          dataSource={filteredReports}
          rowKey="id"
          loading={loading}
          pagination={{ pageSize: 10 }}
          locale={{ emptyText: <Empty description="暂无报告，请在上方提交生成" /> }}
        />
      </SurfaceCard>

      <Modal
        title={viewReport?.title}
        open={viewOpen}
        onCancel={() => setViewOpen(false)}
        width={920}
        footer={[
          <Button key="download" icon={<DownloadOutlined />} onClick={() => { if (viewReport) handleDownload(viewReport); }}>
            下载 Markdown
          </Button>,
          <Button key="close" onClick={() => setViewOpen(false)}>关闭</Button>,
        ]}
      >
        {viewReport?.content && <MarkdownRender content={viewReport.content} />}
      </Modal>

      <Modal
        title={`生成失败${errorReport?.title ? `：${errorReport.title}` : ''}`}
        open={!!errorReport}
        onCancel={() => setErrorReport(null)}
        footer={[
          <Button key="retry" type="primary" icon={<ReloadOutlined />} loading={retryingReportId === errorReport?.id} onClick={() => { if (errorReport) handleRetry(errorReport); }}>
            再次生成
          </Button>,
          <Button key="close" onClick={() => setErrorReport(null)}>关闭</Button>,
        ]}
      >
        <Paragraph copyable>
          {errorReport?.error_msg || '这条失败记录没有保存错误详情，请点击“再次生成”获取新的失败原因。'}
        </Paragraph>
      </Modal>
    </div>
  );
};

export default Reports;
