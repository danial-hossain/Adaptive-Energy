import React from 'react';

export function PageShell({ children, className = '' }) {
  return <div className={`page-shell ${className}`.trim()}>{children}</div>;
}

export function PageHeader({ title, subtitle, badge, action }) {
  return (
    <header className="page-header">
      <div>
        <div className="page-header-title">
          <h1>{title}</h1>
          {badge && <span className="page-header-badge">{badge}</span>}
        </div>
        {subtitle && <p>{subtitle}</p>}
      </div>
      {action && <div className="page-header-actions">{action}</div>}
    </header>
  );
}

export function GlassCard({ as: Element = 'section', className = '', children, ...props }) {
  return <Element className={`surface ${className}`.trim()} {...props}>{children}</Element>;
}

export function PrimaryButton({ as: Element = 'button', className = '', children, ...props }) {
  return <Element className={`button-primary ${className}`.trim()} {...props}>{children}</Element>;
}

export function SecondaryButton({ as: Element = 'button', className = '', children, ...props }) {
  return <Element className={`button-secondary ${className}`.trim()} {...props}>{children}</Element>;
}
