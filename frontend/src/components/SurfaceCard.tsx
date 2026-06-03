import type { FC, ReactNode } from 'react';

interface SurfaceCardProps {
  title?: ReactNode;
  description?: ReactNode;
  extra?: ReactNode;
  children: ReactNode;
  className?: string;
  compact?: boolean;
}

const SurfaceCard: FC<SurfaceCardProps> = ({
  title,
  description,
  extra,
  children,
  className,
  compact,
}) => (
  <section className={['surface-card', compact ? 'surface-card--compact' : '', className].filter(Boolean).join(' ')}>
    {(title || description || extra) && (
      <div className="surface-card__header">
        <div>
          {title && <h2>{title}</h2>}
          {description && <p>{description}</p>}
        </div>
        {extra && <div className="surface-card__extra">{extra}</div>}
      </div>
    )}
    <div className="surface-card__body">{children}</div>
  </section>
);

export default SurfaceCard;
