import type { FC, ReactNode } from 'react';

interface PageHeaderProps {
  title: string;
  description?: string;
  eyebrow?: string;
  actions?: ReactNode;
  children?: ReactNode;
  className?: string;
}

const PageHeader: FC<PageHeaderProps> = ({
  title,
  description,
  eyebrow,
  actions,
  children,
  className,
}) => (
  <section className={['page-header', className].filter(Boolean).join(' ')}>
    <div className="page-header__content">
      {eyebrow && <span className="page-header__eyebrow">{eyebrow}</span>}
      <h1>{title}</h1>
      {description && <p>{description}</p>}
      {children}
    </div>
    {actions && <div className="page-header__actions">{actions}</div>}
  </section>
);

export default PageHeader;
