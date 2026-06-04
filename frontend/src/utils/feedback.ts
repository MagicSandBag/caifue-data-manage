export const TOAST_DURATION = 2;

type FeedbackType = 'success' | 'error' | 'warning' | 'info' | 'loading';

let activeTimer: number | undefined;
let activeToast: HTMLDivElement | null = null;

const typeLabels: Record<FeedbackType, string> = {
  success: '完成',
  error: '失败',
  warning: '提醒',
  info: '提示',
  loading: '处理中',
};

const showToast = (type: FeedbackType, content: string, duration = TOAST_DURATION) => {
  if (typeof document === 'undefined') return;

  if (activeTimer) {
    window.clearTimeout(activeTimer);
    activeTimer = undefined;
  }

  if (!activeToast) {
    activeToast = document.createElement('div');
    activeToast.className = 'app-feedback-toast';
    activeToast.setAttribute('role', type === 'error' ? 'alert' : 'status');
    document.body.appendChild(activeToast);
  }

  activeToast.className = `app-feedback-toast app-feedback-toast--${type}`;
  activeToast.innerHTML = `
    <span class="app-feedback-toast__dot"></span>
    <span class="app-feedback-toast__label">${typeLabels[type]}</span>
    <span class="app-feedback-toast__content"></span>
  `;
  const contentNode = activeToast.querySelector('.app-feedback-toast__content');
  if (contentNode) {
    contentNode.textContent = content;
  }

  window.requestAnimationFrame(() => {
    activeToast?.classList.add('is-visible');
  });

  if (duration > 0) {
    activeTimer = window.setTimeout(() => {
      activeToast?.classList.remove('is-visible');
      const node = activeToast;
      activeToast = null;
      activeTimer = undefined;
      window.setTimeout(() => node?.remove(), 180);
    }, duration * 1000);
  }
};

const getValidationMessage = (error: Record<string, unknown>) => {
  const fields = error.errorFields;
  if (!Array.isArray(fields) || fields.length === 0) return undefined;
  const names = fields
    .map((field) => {
      if (!field || typeof field !== 'object') return undefined;
      const record = field as Record<string, unknown>;
      const name = Array.isArray(record.name) ? record.name.join('.') : record.name;
      return name ? String(name) : undefined;
    })
    .filter(Boolean);
  return names.length ? `请先补全必填项：${names.join('、')}` : '请先检查表单必填项';
};

const stringifyDetail = (value: unknown): string | undefined => {
  if (value == null || value === '') return undefined;
  if (typeof value === 'string') return value;
  if (typeof value === 'number' || typeof value === 'boolean') return String(value);
  if (Array.isArray(value)) {
    const parts = value.map((item) => stringifyDetail(item)).filter(Boolean);
    return parts.length ? parts.join('；') : undefined;
  }
  if (typeof value === 'object') {
    const record = value as Record<string, unknown>;
    return stringifyDetail(record.message)
      || stringifyDetail(record.detail)
      || stringifyDetail(record.msg)
      || stringifyDetail(record.error)
      || JSON.stringify(value);
  }
  return undefined;
};

export const getFeedbackMessage = (source: unknown, fallback: string) => {
  if (!source || typeof source !== 'object') return fallback;
  const record = source as Record<string, unknown>;
  return stringifyDetail(record.message)
    || stringifyDetail(record.detail)
    || stringifyDetail(record.msg)
    || fallback;
};

export const getErrorMessage = (error: unknown, fallback: string) => {
  if (!error || typeof error !== 'object') return fallback;
  const record = error as Record<string, unknown>;
  const response = record.response as Record<string, unknown> | undefined;
  const responseData = response?.data;
  return getValidationMessage(record)
    || stringifyDetail(responseData)
    || stringifyDetail(record.message)
    || fallback;
};

export const toastSuccess = (source: unknown, fallback: string) => {
  showToast('success', getFeedbackMessage(source, fallback));
};

export const toastError = (error: unknown, fallback: string) => {
  showToast('error', getErrorMessage(error, fallback));
};

export const toastWarning = (content: string) => {
  showToast('warning', content);
};

export const toastInfo = (content: string) => {
  showToast('info', content);
};

export const toastLoading = (content: string) => {
  showToast('loading', content, 0);
  return () => {
    if (activeTimer) {
      window.clearTimeout(activeTimer);
      activeTimer = undefined;
    }
    activeToast?.classList.remove('is-visible');
    const node = activeToast;
    activeToast = null;
    window.setTimeout(() => node?.remove(), 180);
  };
};

export const toastBackendResult = (
  response: unknown,
  successFallback: string,
  errorFallback: string,
) => {
  const record = response as Record<string, unknown> | null;
  if (record?.success === false || record?.ok === false) {
    showToast('error', getFeedbackMessage(response, errorFallback));
    return false;
  }
  toastSuccess(response, successFallback);
  return true;
};
