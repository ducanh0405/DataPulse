'use client';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { useI18n } from '../i18n/provider';
import type { Common } from '../i18n/common.en';
import { AskIcon, BriefIcon, LogIcon, ReportIcon } from './icons';

// The phone bottom tabs show Brief, Ask and Audit log only; Report has no tab there.
const items: { href: string; label: keyof Common; Icon: () => React.JSX.Element; also?: string; phone: boolean }[] = [
  { href: '/', label: 'navBrief', Icon: BriefIcon, also: '/alert', phone: true },
  { href: '/ask', label: 'navAsk', Icon: AskIcon, phone: true },
  { href: '/report', label: 'navReport', Icon: ReportIcon, phone: false },
  { href: '/log', label: 'navLog', Icon: LogIcon, phone: true },
];

export function Nav() {
  const { t } = useI18n();
  const path = usePathname().replace(/\/+$/, '') || '/';
  return (
    <nav className="rail" aria-label={t.navMain}>
      <div className="brand">DataPulse</div>
      {items.map(({ href, label, Icon, also, phone }) => (
        <Link
          key={href}
          href={href === '/' ? '/' : `${href}/`}
          prefetch={false}
          className={phone ? 'navlink' : 'navlink hide-phone'}
          aria-current={path === href || path === also ? 'page' : undefined}
        >
          <Icon />
          {t[label]}
        </Link>
      ))}
    </nav>
  );
}
