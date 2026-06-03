import { useEffect, useMemo, useState } from 'react';
import { Button, Empty, Progress, Select, Table, Tag } from 'antd';
import {
  AlertOutlined,
  ArrowRightOutlined,
  BarChartOutlined,
  CheckCircleOutlined,
  FireOutlined,
  FundProjectionScreenOutlined,
  LineChartOutlined,
  TeamOutlined,
  ThunderboltOutlined,
} from '@ant-design/icons';
import { useNavigate } from 'react-router-dom';
import ReactECharts from 'echarts-for-react';
import PageHeader from '@/components/PageHeader';
import StatCard from '@/components/StatCard';
import SurfaceCard from '@/components/SurfaceCard';
import { getWorkbench } from '@/services/dashboard';

const chartColors = ['#14b8a6', '#38bdf8', '#6366f1', '#f59e0b', '#ef4444'];

interface OverviewStats {
  total_students: number;
  ordered_student_count: number;
  refunded_student_count: number;
  active_student_count: number;
  avg_attend_rate: number;
  overall_complete_rate: number;
  high_risk_count: number;
}

interface ManagementStats {
  active_channels: number;
  courses_tracked: number;
  risk_channels: number;
  avg_health_score: number;
}

interface ChannelInsight {
  channel_id: number;
  channel_name: string;
  channel_type: string;
  student_count: number;
  ordered_student_count: number;
  refunded_student_count: number;
  active_student_count: number;
  course_count: number;
  live_course_count: number;
  recorded_course_count: number;
  tracked_course_count: number;
  attend_rate: number;
  complete_rate: number;
  no_study_count: number;
  high_risk_count: number;
  health_score: number;
  status: 'danger' | 'warning' | 'healthy' | 'muted';
  action_text: string;
  latest_course?: string | null;
  latest_live_date?: string | null;
}

interface CourseStat {
  course_id: number;
  course_name: string;
  course_type: 'live' | 'recorded' | string;
  channel_id?: number | null;
  live_date?: string | null;
  expected: number;
  attended: number;
  completed: number;
  attend_rate: number;
  complete_rate: number;
  no_study_count: number;
  high_risk_count: number;
}

interface RiskStudent {
  student_id: number;
  student_name: string;
  course_name: string;
  channel_name?: string | null;
  days_since_live: number;
  risk_type: string;
}

interface WorkQueueItem {
  type: 'channel' | 'student';
  priority: string;
  title: string;
  description: string;
  channel_id?: number | null;
  metric: number;
}

interface WorkbenchData {
  overview: OverviewStats;
  management: ManagementStats;
  channel_insights: ChannelInsight[];
  course_stats: CourseStat[];
  risk_students: RiskStudent[];
  work_queue: WorkQueueItem[];
}

const emptyWorkbench: WorkbenchData = {
  overview: {
    total_students: 0,
    ordered_student_count: 0,
    refunded_student_count: 0,
    active_student_count: 0,
    avg_attend_rate: 0,
    overall_complete_rate: 0,
    high_risk_count: 0,
  },
  management: {
    active_channels: 0,
    courses_tracked: 0,
    risk_channels: 0,
    avg_health_score: 0,
  },
  channel_insights: [],
  course_stats: [],
  risk_students: [],
  work_queue: [],
};

const statusMeta: Record<ChannelInsight['status'], { label: string; color: string; className: string }> = {
  danger: { label: '高风险', color: 'red', className: 'is-danger' },
  warning: { label: '需跟进', color: 'gold', className: 'is-warning' },
  healthy: { label: '稳定', color: 'green', className: 'is-healthy' },
  muted: { label: '待导入', color: 'default', className: 'is-muted' },
};

const typeLabel: Record<string, string> = {
  live: '直播',
  recorded: '录播',
};

const Dashboard = () => {
  const navigate = useNavigate();
  const [workbench, setWorkbench] = useState<WorkbenchData>(emptyWorkbench);
  const [loading, setLoading] = useState(true);
  const [selectedChannelId, setSelectedChannelId] = useState<number | 'all'>('all');

  useEffect(() => {
    setLoading(true);
    getWorkbench()
      .then((res: unknown) => setWorkbench(res as WorkbenchData))
      .catch(() => setWorkbench(emptyWorkbench))
      .finally(() => setLoading(false));
  }, []);

  const selectedChannel = useMemo(
    () => workbench.channel_insights.find((channel) => channel.channel_id === selectedChannelId),
    [selectedChannelId, workbench.channel_insights]
  );

  const scopedCourses = useMemo(() => {
    if (selectedChannelId === 'all') return workbench.course_stats;
    return workbench.course_stats.filter((course) => course.channel_id === selectedChannelId);
  }, [selectedChannelId, workbench.course_stats]);

  const scopedRisks = useMemo(() => {
    if (selectedChannelId === 'all' || !selectedChannel) return workbench.risk_students;
    return workbench.risk_students.filter((student) => student.channel_name === selectedChannel.channel_name);
  }, [selectedChannelId, selectedChannel, workbench.risk_students]);

  const scopeStats = selectedChannel
    ? {
        students: selectedChannel.student_count,
        orderedStudents: selectedChannel.ordered_student_count,
        refundedStudents: selectedChannel.refunded_student_count,
        activeStudents: selectedChannel.active_student_count,
        pending: selectedChannel.high_risk_count || selectedChannel.no_study_count,
        attendRate: selectedChannel.attend_rate,
        completeRate: selectedChannel.complete_rate,
        healthScore: selectedChannel.health_score,
        label: selectedChannel.channel_name,
      }
    : {
        students: workbench.overview.total_students,
        orderedStudents: workbench.overview.ordered_student_count,
        refundedStudents: workbench.overview.refunded_student_count,
        activeStudents: workbench.overview.active_student_count,
        pending: workbench.management.risk_channels,
        attendRate: workbench.overview.avg_attend_rate,
        completeRate: workbench.overview.overall_complete_rate,
        healthScore: workbench.management.avg_health_score,
        label: '全部渠道',
      };

  const workQueue = useMemo(() => {
    if (!selectedChannel) return workbench.work_queue;
    const channelTask: WorkQueueItem[] = selectedChannel.status === 'healthy'
      ? []
      : [{
          type: 'channel',
          priority: selectedChannel.status === 'danger' ? '高' : '中',
          title: selectedChannel.channel_name,
          description: selectedChannel.action_text,
          channel_id: selectedChannel.channel_id,
          metric: selectedChannel.high_risk_count || selectedChannel.no_study_count,
        }];
    const riskTasks = scopedRisks.slice(0, 6).map((student) => ({
      type: 'student' as const,
      priority: student.risk_type === '高风险' ? '高' : '中',
      title: student.student_name,
      description: `${student.course_name} · ${student.days_since_live} 天未学习`,
      channel_id: selectedChannel.channel_id,
      metric: student.days_since_live,
    }));
    return [...channelTask, ...riskTasks];
  }, [scopedRisks, selectedChannel, workbench.work_queue]);

  const topAction = workQueue[0]?.description || '暂无紧急跟进项，重点观察新导入课程表现。';

  const channelOption = {
    color: chartColors,
    tooltip: {
      trigger: 'axis' as const,
      backgroundColor: 'rgba(15, 23, 42, 0.88)',
      borderWidth: 0,
      textStyle: { color: '#fff' },
      axisPointer: { type: 'shadow' as const, shadowStyle: { color: 'rgba(20, 184, 166, 0.08)' } },
    },
    legend: {
      top: 0,
      right: 0,
      data: ['健康分', '到课率', '完课率'],
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { color: '#64748b' },
    },
    grid: { top: 42, left: 78, right: 14, bottom: 18 },
    xAxis: {
      type: 'value' as const,
      max: 100,
      axisLabel: { formatter: '{value}%', color: '#64748b' },
      splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.16)' } },
    },
    yAxis: {
      type: 'category' as const,
      data: workbench.channel_insights.slice(0, 10).map((channel) => channel.channel_name),
      axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.24)' } },
      axisTick: { show: false },
      axisLabel: { color: '#475569', width: 72, overflow: 'truncate' as const },
    },
    series: [
      {
        name: '健康分',
        type: 'bar',
        barWidth: 12,
        itemStyle: { borderRadius: [0, 8, 8, 0] },
        data: workbench.channel_insights.slice(0, 10).map((channel) => channel.health_score),
      },
      {
        name: '到课率',
        type: 'bar',
        barWidth: 12,
        itemStyle: { borderRadius: [0, 8, 8, 0] },
        data: workbench.channel_insights.slice(0, 10).map((channel) => channel.attend_rate),
      },
      {
        name: '完课率',
        type: 'bar',
        barWidth: 12,
        itemStyle: { borderRadius: [0, 8, 8, 0] },
        data: workbench.channel_insights.slice(0, 10).map((channel) => channel.complete_rate),
      },
    ],
  };

  const courseOption = {
    color: chartColors,
    tooltip: {
      trigger: 'axis' as const,
      backgroundColor: 'rgba(15, 23, 42, 0.88)',
      borderWidth: 0,
      textStyle: { color: '#fff' },
      axisPointer: { type: 'shadow' as const, shadowStyle: { color: 'rgba(56, 189, 248, 0.08)' } },
    },
    legend: {
      top: 0,
      right: 0,
      data: ['到课率', '完课率', '未学习'],
      itemWidth: 9,
      itemHeight: 9,
      textStyle: { color: '#64748b' },
    },
    grid: { top: 42, left: 36, right: 24, bottom: 54 },
    xAxis: {
      type: 'category' as const,
      data: scopedCourses.slice(0, 12).map((course) => course.course_name),
      axisLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.24)' } },
      axisTick: { show: false },
      axisLabel: { color: '#64748b', interval: 0, rotate: 18, width: 80, overflow: 'truncate' as const },
    },
    yAxis: [
      {
        type: 'value' as const,
        max: 100,
        axisLabel: { formatter: '{value}%', color: '#64748b' },
        splitLine: { lineStyle: { color: 'rgba(148, 163, 184, 0.16)' } },
      },
      {
        type: 'value' as const,
        axisLabel: { color: '#94a3b8' },
        splitLine: { show: false },
      },
    ],
    series: [
      {
        name: '到课率',
        type: 'bar',
        barWidth: 16,
        itemStyle: { borderRadius: [8, 8, 0, 0] },
        data: scopedCourses.slice(0, 12).map((course) => course.attend_rate),
      },
      {
        name: '完课率',
        type: 'bar',
        barWidth: 16,
        itemStyle: { borderRadius: [8, 8, 0, 0] },
        data: scopedCourses.slice(0, 12).map((course) => course.complete_rate),
      },
      {
        name: '未学习',
        type: 'line',
        yAxisIndex: 1,
        smooth: true,
        symbolSize: 7,
        lineStyle: { width: 3 },
        data: scopedCourses.slice(0, 12).map((course) => course.no_study_count),
      },
    ],
  };

  const courseColumns = [
    {
      title: '课程',
      dataIndex: 'course_name',
      key: 'course_name',
      render: (name: string, row: CourseStat) => (
        <div className="dashboard-course-cell">
          <strong>{name}</strong>
          <span>{typeLabel[row.course_type] || row.course_type} · 应到 {row.expected} 人</span>
        </div>
      ),
    },
    { title: '到课率', dataIndex: 'attend_rate', key: 'attend_rate', render: (value: number) => `${value}%` },
    { title: '完课率', dataIndex: 'complete_rate', key: 'complete_rate', render: (value: number) => `${value}%` },
    {
      title: '未学习',
      dataIndex: 'no_study_count',
      key: 'no_study_count',
      render: (value: number, row: CourseStat) => (
        <Tag color={row.high_risk_count > 0 ? 'red' : value > 0 ? 'gold' : 'green'}>{value} 人</Tag>
      ),
    },
  ];

  const riskColumns = [
    { title: '学员', dataIndex: 'student_name', key: 'student_name' },
    { title: '渠道', dataIndex: 'channel_name', key: 'channel_name' },
    { title: '课程', dataIndex: 'course_name', key: 'course_name' },
    { title: '未学习天数', dataIndex: 'days_since_live', key: 'days_since_live', render: (value: number) => `${value} 天` },
    {
      title: '状态',
      dataIndex: 'risk_type',
      key: 'risk_type',
      render: (type: string) => <Tag color={type === '高风险' ? 'red' : 'gold'}>{type}</Tag>,
    },
  ];

  return (
    <div className="page-stack dashboard-workbench">
      <PageHeader
        eyebrow="Command Center"
        title="运营数据看板"
        description="先按渠道判断经营健康度，再下钻课程和学员风险；运营看到待办，管理者看到盘面。"
        actions={(
          <Select
            className="dashboard-channel-select"
            value={selectedChannelId}
            onChange={setSelectedChannelId}
            showSearch
            optionFilterProp="label"
            options={[
              { value: 'all', label: '全部渠道' },
              ...workbench.channel_insights.map((channel) => ({
                value: channel.channel_id,
                label: `${channel.channel_name} · ${statusMeta[channel.status].label}`,
              })),
            ]}
          />
        )}
      >
        <div className="dashboard-hero-summary">
          <div>
            <span>今日优先</span>
            <strong>{topAction}</strong>
          </div>
          <div>
            <span>管理者关注</span>
            <strong>{workbench.management.risk_channels} 个异常渠道 · 健康分 {workbench.management.avg_health_score}</strong>
          </div>
          <div>
            <span>当前范围</span>
            <strong>{scopeStats.label} · {scopedCourses.length} 门课程</strong>
          </div>
        </div>
      </PageHeader>

      <div className="metric-grid dashboard-metric-grid">
        <article className="stat-card stat-card--teal student-stat-card">
          <div className="stat-card__top">
            <span className="stat-card__title">{selectedChannel ? '渠道学员' : '学员概览'}</span>
            <span className="stat-card__icon"><TeamOutlined /></span>
          </div>
          <div className="stat-card__value">
            <span>{scopeStats.activeStudents}</span>
            <small>在读</small>
          </div>
          <div className="student-stat-card__split">
            <span>下单 <strong>{scopeStats.orderedStudents}</strong></span>
            <span>退款 <strong>{scopeStats.refundedStudents}</strong></span>
          </div>
        </article>
        <StatCard
          title={selectedChannel ? '待跟进人数' : '异常渠道'}
          value={scopeStats.pending}
          description={selectedChannel ? '高风险优先，其次未学习' : '存在高风险或未学习积压的渠道'}
          icon={<AlertOutlined />}
          tone={scopeStats.pending > 0 ? 'red' : 'green'}
        />
        <StatCard
          title="平均到课率"
          value={scopeStats.attendRate}
          suffix="%"
          description="直播到课与录播参与的综合表现"
          icon={<BarChartOutlined />}
          tone="blue"
        />
        <StatCard
          title="整体完课率"
          value={scopeStats.completeRate}
          suffix="%"
          description={`健康分 ${scopeStats.healthScore}，用于管理层快速判断`}
          icon={<CheckCircleOutlined />}
          tone="green"
        />
      </div>

      <div className="dashboard-focus-grid">
        <SurfaceCard
          title="渠道健康排序"
          description="第一层先看渠道：谁规模大、谁风险高、谁需要今天处理。"
          extra={<Tag className="soft-tag">{workbench.management.active_channels} 个活跃渠道</Tag>}
        >
          {workbench.channel_insights.length ? (
            <div className="dashboard-channel-list">
              {workbench.channel_insights.map((channel) => {
                const meta = statusMeta[channel.status];
                const active = selectedChannelId === channel.channel_id;
                return (
                  <button
                    key={channel.channel_id}
                    type="button"
                    className={['dashboard-channel-card', meta.className, active ? 'is-active' : ''].join(' ')}
                    onClick={() => setSelectedChannelId(channel.channel_id)}
                  >
                    <div className="dashboard-channel-card__header">
                      <div>
                        <h3>{channel.channel_name}</h3>
                        <span>
                          在读 {channel.active_student_count} · 下单 {channel.ordered_student_count} · 退款 {channel.refunded_student_count}
                        </span>
                      </div>
                      <Tag color={meta.color}>{meta.label}</Tag>
                    </div>
                    <div className="dashboard-channel-card__metrics">
                      <span>到课 <strong>{channel.attend_rate}%</strong></span>
                      <span>完课 <strong>{channel.complete_rate}%</strong></span>
                      <span>风险 <strong>{channel.high_risk_count}</strong></span>
                    </div>
                    <Progress percent={Math.round(channel.health_score)} showInfo={false} strokeColor="#14b8a6" trailColor="rgba(148, 163, 184, 0.16)" />
                    <p>{channel.action_text}</p>
                  </button>
                );
              })}
            </div>
          ) : (
            <Empty description={loading ? '正在加载渠道数据' : '暂无渠道数据'} />
          )}
        </SurfaceCard>

        <SurfaceCard
          title="运营优先队列"
          description="每天先处理这里：渠道异常、未学习学员、超阈值风险。"
          extra={selectedChannel && (
            <Button type="link" size="small" onClick={() => navigate(`/user-management/${selectedChannel.channel_id}`)}>
              去处理 <ArrowRightOutlined />
            </Button>
          )}
        >
          {workQueue.length ? (
            <div className="dashboard-task-list">
              {workQueue.map((task, index) => (
                <button
                  key={`${task.type}-${task.title}-${index}`}
                  type="button"
                  className="dashboard-task"
                  onClick={() => task.channel_id && navigate(`/user-management/${task.channel_id}`)}
                >
                  <span className={task.priority === '高' ? 'dashboard-task__rank is-high' : 'dashboard-task__rank'}>{index + 1}</span>
                  <span className="dashboard-task__content">
                    <strong>{task.title}</strong>
                    <small>{task.description}</small>
                  </span>
                  <Tag color={task.priority === '高' ? 'red' : 'gold'}>{task.priority}</Tag>
                </button>
              ))}
            </div>
          ) : (
            <Empty description={loading ? '正在计算待办' : '暂无待处理事项'} />
          )}
        </SurfaceCard>
      </div>

      <div className="dashboard-chart-grid">
        <SurfaceCard title="渠道表现矩阵" description="管理者视角：比较渠道健康分、到课率和完课率。">
          {workbench.channel_insights.length ? (
            <ReactECharts option={channelOption} style={{ height: 330 }} />
          ) : (
            <Empty description="暂无渠道表现数据" />
          )}
        </SurfaceCard>
        <SurfaceCard title="课程表现变化" description={selectedChannel ? `${selectedChannel.channel_name} 的课程表现` : '全渠道课程表现'}>
          {scopedCourses.length ? (
            <ReactECharts option={courseOption} style={{ height: 330 }} />
          ) : (
            <Empty description="暂无课程表现数据" />
          )}
        </SurfaceCard>
      </div>

      <div className="dashboard-table-grid">
        <SurfaceCard
          title="课程短板清单"
          description="按未学习和高风险排序，运营可以直接判断下一步跟进对象。"
          extra={<Tag className="soft-tag"><FundProjectionScreenOutlined /> {scopedCourses.length} 门</Tag>}
        >
          <Table
            columns={courseColumns}
            dataSource={scopedCourses}
            rowKey="course_id"
            pagination={{ pageSize: 6, showSizeChanger: false }}
            size="small"
            loading={loading}
          />
        </SurfaceCard>

        <SurfaceCard
          title="风险学员"
          description="跨课程累计风险，不只看单节课。"
          extra={<Tag color={scopedRisks.length ? 'red' : 'green'}><FireOutlined /> {scopedRisks.length}</Tag>}
        >
          <Table
            columns={riskColumns}
            dataSource={scopedRisks.slice(0, 8)}
            rowKey={(row) => `${row.student_id}-${row.course_name}`}
            pagination={false}
            size="small"
            loading={loading}
          />
        </SurfaceCard>
      </div>

      <SurfaceCard
        className="dashboard-executive-strip"
        title="管理者读数"
        description="这部分只保留关键经营判断，不堆细节。"
      >
        <div className="dashboard-executive-grid">
          <div>
            <LineChartOutlined />
            <span>全局健康分</span>
            <strong>{workbench.management.avg_health_score}</strong>
          </div>
          <div>
            <ThunderboltOutlined />
            <span>已追踪课程</span>
            <strong>{workbench.management.courses_tracked}</strong>
          </div>
          <div>
            <AlertOutlined />
            <span>异常渠道</span>
            <strong>{workbench.management.risk_channels}</strong>
          </div>
          <div>
            <CheckCircleOutlined />
            <span>整体完课率</span>
            <strong>{workbench.overview.overall_complete_rate}%</strong>
          </div>
        </div>
      </SurfaceCard>
    </div>
  );
};

export default Dashboard;
