import { BrowserRouter, Routes, Route, Navigate } from 'react-router-dom';
import { ConfigProvider } from 'antd';
import zhCN from 'antd/locale/zh_CN';
import MainLayout from './layouts/MainLayout';
import Dashboard from './pages/Dashboard';
import UserManagement from './pages/UserManagement';
import ChannelStudents from './pages/UserManagement/ChannelStudents';
import Courses from './pages/Courses';
import ChannelCalendar from './pages/Courses/ChannelCalendar';
import DataImport from './pages/DataImport';
import Reports from './pages/Reports';
import AISettings from './pages/Settings/AI';
import FeishuSettings from './pages/Settings/Feishu';
import Prompts from './pages/Settings/Prompts';

const App: React.FC = () => (
  <ConfigProvider
    locale={zhCN}
    theme={{
      token: {
        colorPrimary: '#14b8a6',
        colorInfo: '#38bdf8',
        colorSuccess: '#22c55e',
        colorWarning: '#f59e0b',
        colorError: '#ef4444',
        colorTextBase: '#0f172a',
        colorBgBase: '#f7f9fc',
        colorBorder: 'rgba(148, 163, 184, 0.28)',
        borderRadius: 10,
        borderRadiusLG: 12,
        boxShadow: '0 18px 55px rgba(15, 23, 42, 0.08)',
        fontFamily:
          'Inter, ui-sans-serif, system-ui, -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif',
      },
      components: {
        Button: {
          controlHeight: 36,
          borderRadius: 9,
          primaryShadow: '0 12px 26px rgba(20, 184, 166, 0.24)',
        },
        Card: {
          borderRadiusLG: 12,
          headerFontSize: 15,
          paddingLG: 18,
        },
        Table: {
          headerBg: '#f8fafc',
          headerColor: '#475569',
          rowHoverBg: 'rgba(20, 184, 166, 0.05)',
          cellPaddingBlock: 11,
          cellPaddingInline: 14,
        },
        Modal: {
          borderRadiusLG: 14,
        },
      },
    }}
  >
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<MainLayout />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<Dashboard />} />
          <Route path="user-management" element={<UserManagement />} />
          <Route path="user-management/:channelId" element={<ChannelStudents />} />
          <Route path="courses" element={<Courses />} />
          <Route path="courses/:channelId" element={<ChannelCalendar />} />
          <Route path="data-import" element={<DataImport />} />
          <Route path="reports" element={<Reports />} />
          <Route path="settings/ai" element={<AISettings />} />
          <Route path="settings/feishu" element={<FeishuSettings />} />
          <Route path="settings/prompts" element={<Prompts />} />
        </Route>
      </Routes>
    </BrowserRouter>
  </ConfigProvider>
);

export default App;
