import type { FC, ReactNode } from 'react';

interface StatCardProps {
  title: string;
  value: ReactNode;
  suffix?: ReactNode;
  description?: ReactNode;
  icon?: ReactNode;
  tone?: 'teal' | 'blue' | 'indigo' | 'green' | 'amber' | 'red';
  className?: string;
}

const StatCard: FC<StatCardProps> = ({
  title,
  value,
  suffix,
  description,
  icon,
  tone = 'teal',
  className,
}) => (
  <article className={['stat-card', `stat-card--${tone}`, className].filter(Boolean).join(' ')}>
    <div className="stat-card__top">
      <span className="stat-card__title">{title}</span>
      {icon && <span className="stat-card__icon">{icon}</span>}
    </div>
    <div className="stat-card__value">
      <span>{value}</span>
      {suffix && <small>{suffix}</small>}
    </div>
    {description && <div className="stat-card__description">{description}</div>}
  </article>
);

export default StatCard;
