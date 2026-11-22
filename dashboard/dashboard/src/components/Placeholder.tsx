'use client';
import type { Common } from '../i18n/common.en';
import { useI18n } from '../i18n/provider';

export function Placeholder({ title }: { title: keyof Common }) {
  const { t } = useI18n();
  return (
    <div className="page">
      <h1>{t[title]}</h1>
      <p>{t.placeholder}</p>
    </div>
  );
}
