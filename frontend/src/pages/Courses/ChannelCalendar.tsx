import React, { useEffect, useState, useCallback, useRef } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { Calendar, Tag, Button, Modal, Form, Input, Select, Spin, DatePicker, Space } from 'antd';
import { LeftOutlined, RightOutlined, PlusOutlined, EditOutlined, DeleteOutlined } from '@ant-design/icons';
import PageHeader from '@/components/PageHeader';
import SurfaceCard from '@/components/SurfaceCard';
import { createCourse, updateCourse, deleteCourse, getNextLessonNo, getChannelCalendar, syncRecordedSchedule } from '@/services/course';
import { getChannels } from '@/services/channel';
import { toastError, toastSuccess } from '@/utils/feedback';
import dayjs, { Dayjs } from 'dayjs';

const TIME_SLOTS = [
  '08:00-10:00', '10:00-12:00', '12:00-14:00',
  '14:00-16:00', '16:00-18:00', '18:00-20:00', '20:00-22:00',
];

interface CourseItem {
  id: number;
  name: string;
  type: string;
  lesson_no: string;
  live_date?: string;
  time_slot: string;
  status: string;
}

const ChannelCalendar: React.FC = () => {
  const { channelId } = useParams<{ channelId: string }>();
  const navigate = useNavigate();
  const [channel, setChannel] = useState<any>(null);
  const [currentMonth, setCurrentMonth] = useState(dayjs());
  const [calendarData, setCalendarData] = useState<Record<string, CourseItem[]>>({});
  const [loading, setLoading] = useState(false);
  const [modalOpen, setModalOpen] = useState(false);
  const [selectedDate, setSelectedDate] = useState('');
  const [editItem, setEditItem] = useState<CourseItem | null>(null);
  const [form] = Form.useForm();
  const [coursesLoading, setCoursesLoading] = useState(false);
  const [syncingRecorded, setSyncingRecorded] = useState(false);
  const navigating = useRef(false);

  const loadCalendar = useCallback(async () => {
    if (!channelId) return;
    setLoading(true);
    try {
      const res: any = await getChannelCalendar(Number(channelId), currentMonth.year(), currentMonth.month() + 1);
      setCalendarData(res || {});
    } finally {
      setLoading(false);
    }
  }, [channelId, currentMonth]);

  useEffect(() => {
    getChannels().then((res: unknown) => {
      const list = Array.isArray(res) ? res as any[] : [];
      setChannel(list.find((c) => c.id === Number(channelId)));
    });
    loadCalendar();
  }, [channelId, loadCalendar]);

  const handleAddCourse = async (slot: string) => {
    if (!channelId) return;
    setEditItem(null);
    form.resetFields();
    form.setFieldsValue({ time_slot: slot, type: 'live', live_date: dayjs(selectedDate) });

    const nextLive: any = await getNextLessonNo(Number(channelId), 'live');
    form.setFieldsValue({
      lesson_no: nextLive?.lesson_no || '01',
    });

    setSelectedDate(selectedDate);
    setModalOpen(true);
  };

  const handleTypeChange = async (type: string) => {
    if (!channelId) return;
    const next: any = await getNextLessonNo(Number(channelId), type);
    form.setFieldsValue({ lesson_no: next?.lesson_no || '01' });
  };

  const handleEditCourse = (course: CourseItem) => {
    setEditItem(course);
    form.setFieldsValue({
      name: course.name,
      type: course.type,
      lesson_no: course.lesson_no,
      live_date: dayjs(course.live_date || selectedDate),
      time_slot: course.time_slot,
    });
    setModalOpen(true);
  };

  const handleDeleteCourse = async (course: CourseItem) => {
    try {
      const res = await deleteCourse(course.id);
      toastSuccess(res, '课程已删除');
      loadCalendar();
    } catch (error: any) {
      toastError(error, '课程删除失败');
    }
  };

  const handleSyncRecordedSchedule = async () => {
    if (!channelId) return;
    setSyncingRecorded(true);
    try {
      const res: any = await syncRecordedSchedule(Number(channelId));
      toastSuccess(res, `已同步 ${res?.synced_count ?? 0} 节录播课`);
      loadCalendar();
    } catch (error: any) {
      toastError(error, '自动排录播课失败');
    } finally {
      setSyncingRecorded(false);
    }
  };

  const handleSubmit = async () => {
    setCoursesLoading(true);
    try {
      const values = await form.validateFields();
      if (editItem) {
        const res = await updateCourse(editItem.id, {
          ...values,
          live_date: values.live_date ? values.live_date.format('YYYY-MM-DD') : selectedDate,
        });
        toastSuccess(res, '课程更新成功');
      } else {
        const res = await createCourse({
          ...values,
          channel_id: Number(channelId),
          live_date: values.live_date ? values.live_date.format('YYYY-MM-DD') : selectedDate,
          status: 'planned',
        });
        toastSuccess(res, '课程创建成功');
      }
      setModalOpen(false);
      form.resetFields();
      setEditItem(null);
      loadCalendar();
    } catch (error: any) {
      toastError(error, editItem ? '课程更新失败' : '课程创建失败');
    } finally {
      setCoursesLoading(false);
    }
  };

  const dateCellRender = (date: Dayjs) => {
    const key = date.format('YYYY-MM-DD');
    const courses = calendarData[key];
    if (!courses || courses.length === 0) return null;

    return (
      <div style={{ padding: '2px 0' }}>
        {courses.map((c) => (
          <div
            key={c.id}
            className={['calendar-course-chip', c.type === 'recorded' ? 'calendar-course-chip--recorded' : ''].filter(Boolean).join(' ')}
            onClick={(e) => {
              e.stopPropagation();
              setSelectedDate(key);
              handleEditCourse(c);
            }}
          >
            <Tag color={c.type === 'live' ? 'blue' : 'green'} style={{ fontSize: 10, padding: '0 4px', lineHeight: '16px', marginRight: 4 }}>
              {c.type === 'live' ? '直播' : '录播'}
            </Tag>
            <span className="calendar-course-chip__text">{c.time_slot?.slice(0, 5)} {c.lesson_no} {c.name}</span>
          </div>
        ))}
      </div>
    );
  };

  const renderDayModal = () => {
    const courses = calendarData[selectedDate] || [];

    return (
      <Modal
        title={`排课 - ${selectedDate}`}
        open={!!selectedDate && !modalOpen}
        onCancel={() => setSelectedDate('')}
        footer={null}
        width={520}
      >
        {TIME_SLOTS.map((slot) => {
          const slotCourses = courses.filter((c) => c.time_slot === slot);
          return (
            <div key={slot} className="schedule-row">
              <div className="schedule-row__time">{slot}</div>
              <div className="schedule-row__content">
                {slotCourses.length > 0 ? (
                  slotCourses.map((c) => (
                    <div key={c.id} style={{ display: 'flex', alignItems: 'center', gap: 8 }}>
                      <Tag color={c.type === 'live' ? 'blue' : 'green'}>
                        {c.type === 'live' ? '直播' : '录播'}
                      </Tag>
                      <span>{c.lesson_no} {c.name}</span>
                      <a onClick={() => handleEditCourse(c)}><EditOutlined /></a>
                      <a style={{ color: 'red' }} onClick={() => handleDeleteCourse(c)}><DeleteOutlined /></a>
                    </div>
                  ))
                ) : (
                  <Button type="dashed" size="small" icon={<PlusOutlined />} onClick={() => handleAddCourse(slot)}>
                    添加课程
                  </Button>
                )}
              </div>
            </div>
          );
        })}
      </Modal>
    );
  };

  return (
    <div className="page-stack">
      <PageHeader
        eyebrow="Calendar"
        title={channel?.name || '渠道排课日历'}
        description="按日期和时间段维护直播课、录播课安排，点击日期可快速添加或编辑课程。"
        actions={(
          <Space>
            <Button onClick={handleSyncRecordedSchedule} loading={syncingRecorded}>自动排录播课</Button>
            <Button onClick={() => navigate('/courses')}>返回渠道列表</Button>
          </Space>
        )}
      />

      <SurfaceCard>
        <Spin spinning={loading}>
          <Calendar
            value={currentMonth}
            headerRender={() => (
              <div className="calendar-toolbar">
                <Button
                  type="text"
                  icon={<LeftOutlined />}
                  onClick={() => {
                    navigating.current = true;
                    setCurrentMonth(currentMonth.subtract(1, 'month'));
                    setTimeout(() => { navigating.current = false; }, 200);
                  }}
                />
                <span className="calendar-toolbar__month">
                  {currentMonth.format('YYYY年M月')}
                </span>
                <Button
                  type="text"
                  icon={<RightOutlined />}
                  onClick={() => {
                    navigating.current = true;
                    setCurrentMonth(currentMonth.add(1, 'month'));
                    setTimeout(() => { navigating.current = false; }, 200);
                  }}
                />
              </div>
            )}
            onSelect={(date) => {
              if (navigating.current) return;
              setSelectedDate(date.format('YYYY-MM-DD'));
            }}
            cellRender={(date, info) => {
              if (info.type === 'date') return dateCellRender(date);
              return null;
            }}
          />
        </Spin>
      </SurfaceCard>

      {renderDayModal()}

      <Modal
        title={editItem ? '编辑课程' : '添加课程'}
        open={modalOpen}
        onOk={handleSubmit}
        onCancel={() => { setModalOpen(false); setEditItem(null); }}
        confirmLoading={coursesLoading}
        width={480}
      >
        <Form form={form} layout="vertical">
          <Form.Item name="type" label="类型" rules={[{ required: true }]}>
            <Select onChange={handleTypeChange} options={[
              { value: 'live', label: '直播' },
              { value: 'recorded', label: '录播' },
            ]} />
          </Form.Item>
          <Form.Item name="name" label="课程名" rules={[{ required: true, message: '请输入课程名' }]}>
            <Input placeholder="如：儿童财商教育入门" />
          </Form.Item>
          <Form.Item name="lesson_no" label="课序号">
            <Input placeholder="自动生成，可手动修改" />
          </Form.Item>
          <Form.Item name="live_date" label="开课日期" rules={[{ required: true, message: '请选择开课日期' }]}>
            <DatePicker style={{ width: '100%' }} />
          </Form.Item>
          <Form.Item name="time_slot" label="时段" rules={[{ required: true }]}>
            <Select options={TIME_SLOTS.map((s) => ({ value: s, label: s }))} />
          </Form.Item>
        </Form>
      </Modal>
    </div>
  );
};

export default ChannelCalendar;
