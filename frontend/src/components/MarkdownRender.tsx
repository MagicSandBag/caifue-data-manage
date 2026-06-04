import React from 'react';
import ReactMarkdown from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Button } from 'antd';
import { CopyOutlined } from '@ant-design/icons';
import { toastSuccess } from '@/utils/feedback';

const MarkdownRender: React.FC<{ content: string }> = ({ content }) => {
  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(content);
      toastSuccess(null, '已复制到剪贴板');
    } catch {
      const textarea = document.createElement('textarea');
      textarea.value = content;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
      toastSuccess(null, '已复制到剪贴板');
    }
  };

  return (
    <div>
      <div className="markdown-body">
        <ReactMarkdown remarkPlugins={[remarkGfm]}>{content}</ReactMarkdown>
      </div>
      <div style={{ marginTop: 18, paddingTop: 14, borderTop: '1px solid var(--border)', textAlign: 'right' }}>
        <Button icon={<CopyOutlined />} onClick={handleCopy} size="small">
          复制报告
        </Button>
      </div>
    </div>
  );
};

export default MarkdownRender;
