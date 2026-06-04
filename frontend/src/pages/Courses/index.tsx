import { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Empty, Input, Tag } from 'antd';
import { CalendarOutlined, PlayCircleOutlined, VideoCameraOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { getChannels } from '@/services/channel';
import { getCourses } from '@/services/course';

interface ChannelItem {
  id: number;
  name: string;
  type: string;
  student_count: number;
}

interface CourseCount {
  live: number;
  recorded: number;
}

const typeLabels: Record<string, { label: string; color: string }> = {
  partner: { label: '合作主播', color: 'blue' },
  own: { label: '自有渠道', color: 'green' },
  class: { label: '班级', color: 'orange' },
  other: { label: '其他', color: 'default' },
};

const Courses = () => {
  const navigate = useNavigate();
  const [channels, setChannels] = useState<ChannelItem[]>([]);
  const [courseCounts, setCourseCounts] = useState<Record<number, CourseCount>>({});
  const [search, setSearch] = useState('');

  const load = async () => {
    const res: unknown = await getChannels();
    const list: ChannelItem[] = Array.isArray(res) ? res : [];
    setChannels(list);

    const counts: Record<number, CourseCount> = {};
    await Promise.all(
      list.map(async (channel) => {
        try {
          const coursesRes: unknown = await getCourses({ channel_id: channel.id });
          const courses = Array.isArray(coursesRes) ? coursesRes : [];
          counts[channel.id] = {
            live: courses.filter((course: { type: string }) => course.type === 'live').length,
            recorded: courses.filter((course: { type: string }) => course.type === 'recorded').length,
          };
        } catch {
          counts[channel.id] = { live: 0, recorded: 0 };
        }
      })
    );
    setCourseCounts(counts);
  };

  useEffect(() => { load(); }, []);

  const filtered = channels.filter((channel) =>
    channel.name.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Schedule"
        title="排课管理"
        description="按渠道进入课程日历，快速维护直播和录播课程的日期、时段与课程序号。"
      />

      <div className="toolbar">
        <div className="toolbar__left">
          <Input.Search
            placeholder="搜索渠道名称"
            style={{ width: 320 }}
            onSearch={setSearch}
            onChange={(event) => setSearch(event.target.value)}
            allowClear
          />
        </div>
        <div className="toolbar__right">
          <span className="status-pill">可排课渠道 {filtered.length} 个</span>
        </div>
      </div>

      {filtered.length === 0 ? (
        <SurfaceCard>
          <Empty description="暂无渠道" />
        </SurfaceCard>
      ) : (
        <div className="card-grid">
          {filtered.map((channel) => {
            const type = typeLabels[channel.type] || typeLabels.other;
            return (
              <article
                key={channel.id}
                className="entity-card"
                onClick={() => navigate(`/courses/${channel.id}`)}
              >
                <div className="entity-card__header">
                  <h2 className="entity-card__title">{channel.name}</h2>
                  <Tag color={type.color}>{type.label}</Tag>
                </div>
                <div className="entity-card__meta">
                  <span><VideoCameraOutlined /> 直播课：<strong>{courseCounts[channel.id]?.live ?? '-'}</strong> 节</span>
                  <span><PlayCircleOutlined /> 录播课：<strong>{courseCounts[channel.id]?.recorded ?? '-'}</strong> 节</span>
                  <span>在读学员：<strong>{channel.student_count}</strong></span>
                </div>
                <div className="entity-card__footer">
                  <span className="muted-text"><CalendarOutlined /> 进入排课日历</span>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
};

export default Courses;
