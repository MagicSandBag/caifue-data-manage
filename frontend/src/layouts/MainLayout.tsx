import { useMemo, useState } from 'react';
import { Outlet, useLocation, useNavigate } from 'react-router-dom';
import { Layout, Menu } from 'antd';
import {
  CalendarOutlined,
  CloudUploadOutlined,
  DashboardOutlined,
  FileTextOutlined,
  MoneyCollectOutlined,
  SettingOutlined,
  TeamOutlined,
} from '@ant-design/icons';

const { Header, Sider, Content } = Layout;

const moduleMeta = [
  {
    key: '/dashboard',
    title: '数据看板',
    description: '课程表现、渠道结构与风险学员的实时概览',
  },
  {
    key: '/user-management',
    title: '渠道与学员',
    description: '维护渠道、学员、导入名单和学习跟进',
  },
  {
    key: '/courses',
    title: '排课管理',
    description: '按渠道安排直播课与录播课节奏',
  },
  {
    key: '/data-import',
    title: '日常数据管理',
    description: '上传小鹅通数据并完成解析、匹配和导入',
  },
  {
    key: '/reports',
    title: '学情报告',
    description: '按渠道生成综合和单课学情分析',
  },
  {
    key: '/settings/ai',
    title: 'AI 接口配置',
    description: '配置 OpenAI 兼容模型与连接测试',
  },
  {
    key: '/settings/feishu',
    title: '飞书配置',
    description: '配置报告推送到飞书云文档的应用凭证',
  },
  {
    key: '/settings/prompts',
    title: '提示词管理',
    description: '维护报告生成的分析要求和输出格式',
  },
];

const menuItems = [
  { key: '/dashboard', icon: <DashboardOutlined />, label: '数据看板' },
  { key: '/user-management', icon: <TeamOutlined />, label: '渠道学员' },
  { key: '/courses', icon: <CalendarOutlined />, label: '排课管理' },
  { key: '/data-import', icon: <CloudUploadOutlined />, label: '日常数据' },
  { key: '/reports', icon: <FileTextOutlined />, label: '学情报告' },
  {
    key: '/settings',
    icon: <SettingOutlined />,
    label: '系统设置',
    children: [
      { key: '/settings/ai', label: 'AI 接口配置' },
      { key: '/settings/feishu', label: '飞书配置' },
      { key: '/settings/prompts', label: '提示词管理' },
    ],
  },
];

const getSelectedKey = (pathname: string) => {
  if (pathname.startsWith('/user-management')) return '/user-management';
  if (pathname.startsWith('/courses')) return '/courses';
  if (pathname.startsWith('/settings/prompts')) return '/settings/prompts';
  if (pathname.startsWith('/settings/feishu')) return '/settings/feishu';
  if (pathname.startsWith('/settings/ai')) return '/settings/ai';
  return moduleMeta.find((item) => pathname.startsWith(item.key))?.key || '/dashboard';
};

const MainLayout: React.FC = () => {
  const [collapsed, setCollapsed] = useState(false);
  const navigate = useNavigate();
  const location = useLocation();
  const selectedKey = getSelectedKey(location.pathname);

  const currentMeta = useMemo(() => {
    if (location.pathname.startsWith('/user-management/')) {
      return {
        title: '渠道详情',
        description: '学员、学习数据、导入记录与渠道报表',
      };
    }
    if (location.pathname.startsWith('/courses/')) {
      return {
        title: '渠道排课日历',
        description: '按日期和时段维护课程安排',
      };
    }
    return moduleMeta.find((item) => item.key === selectedKey) || moduleMeta[0];
  }, [location.pathname, selectedKey]);

  return (
    <Layout className="app-shell">
      <Sider
        className="app-sider"
        width={252}
        collapsedWidth={86}
        collapsible
        collapsed={collapsed}
        onCollapse={setCollapsed}
        trigger={null}
      >
        <div className="app-sider__inner">
          <button
            className="app-brand"
            type="button"
            onClick={() => navigate('/dashboard')}
            aria-label="返回数据看板"
          >
            <span className="app-brand__mark">
              <MoneyCollectOutlined />
            </span>
            {!collapsed && (
              <span className="app-brand__text">
                <span className="app-brand__title">皂富鹅财商</span>
                <span className="app-brand__subtitle">Operations Console</span>
              </span>
            )}
          </button>
          <Menu
            className="app-menu"
            mode="inline"
            selectedKeys={[selectedKey]}
            openKeys={collapsed ? [] : selectedKey.startsWith('/settings') ? ['/settings'] : undefined}
            inlineCollapsed={collapsed}
            items={menuItems}
            onClick={({ key }) => navigate(key)}
          />
          {!collapsed && (
            <div className="app-sider__footer">
              <strong>实时驱动</strong>
              <br />
              学员状态由直播、录播与导入数据计算。
            </div>
          )}
        </div>
      </Sider>
      <Layout className="app-main-layout">
        <Header className="app-header">
          <div className="app-header__left">
            <span className="app-header__label">{currentMeta.description}</span>
            <span className="app-header__title">{currentMeta.title}</span>
          </div>
          <div className="app-header__right">
            <span className="status-pill">本地运营后台</span>
          </div>
        </Header>
        <Content className="app-content">
          <div className="content-frame">
            <Outlet />
          </div>
        </Content>
      </Layout>
    </Layout>
  );
};

export default MainLayout;
