import React from 'react';
import { PageHeader } from './DesignSystem';

export default function SectionHeader({ title, subtitle, badge, action }) {
  return <PageHeader title={title} subtitle={subtitle} badge={badge} action={action} />;
}
