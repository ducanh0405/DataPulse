'use client';
import { usePathname } from 'next/navigation';
import type { ReactNode } from 'react';
import { useI18n } from '../i18n/provider';
import { AskBar } from './AskBar';
import { Nav } from './Nav';
import { TopBar } from './TopBar';

export function Shell({ children }: { children: ReactNode }) {
  const { t } = useI18n();
  // The Ask page has its own input, so the global ask bar would be a second one.
  const onAsk = usePathname().replace(/\/+$/, '') === '/ask';
  return (
    <div className="app">
      <a className="skip" href="#main">
        {t.skipToContent}
      </a>
      <Nav />
      <div className="col">
        <TopBar />
        <main id="main" tabIndex={-1}>
          {children}
        </main>
        {!onAsk && <AskBar />}
      </div>
    </div>
  );
}
