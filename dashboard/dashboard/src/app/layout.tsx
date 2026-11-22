import type { Metadata } from 'next';
import { IBM_Plex_Sans } from 'next/font/google';
import type { ReactNode } from 'react';
import { Shell } from '../components/Shell';
import { I18nProvider } from '../i18n/provider';
import { RegionProvider } from '../region';
import './globals.css';

const sans = IBM_Plex_Sans({ subsets: ['latin', 'vietnamese'], weight: ['400', '500', '600', '700'], display: 'swap', variable: '--font-sans' });

export const metadata: Metadata = { title: 'DataPulse' };

// Runs before first paint: the saved theme, dark when nothing is saved (the OS setting is not followed).
const themeScript = `try{document.documentElement.dataset.theme=localStorage.getItem('dp-theme')==='light'?'light':'dark'}catch(e){}`;

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" data-theme="dark" className={sans.variable} suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
      </head>
      <body>
        <I18nProvider>
          <RegionProvider>
            <Shell>{children}</Shell>
          </RegionProvider>
        </I18nProvider>
      </body>
    </html>
  );
}
