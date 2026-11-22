'use client';
import { useEffect, useState } from 'react';
import { createClient, pickMockBrief } from '../api/client';
import type { Brief, Status } from '../api/types';
import { config } from '../config';
import { formatBriefDate, formatThrough } from '../i18n/format';
import { useI18n } from '../i18n/provider';
import { regionLabel } from '../i18n/names';
import { useRegion } from '../region';
import { MoonIcon, SunIcon } from './icons';

export function TopBar() {
  const { lang, setLang, t } = useI18n();
  const [data, setData] = useState<{ brief: Brief; status: Status } | 'failed' | null>(null);
  const { region, setRegion } = useRegion();
  const [theme, setTheme] = useState<'dark' | 'light'>('dark');

  // The layout script already set data-theme before first paint; this only syncs the button.
  useEffect(() => setTheme(document.documentElement.dataset.theme === 'light' ? 'light' : 'dark'), []);

  useEffect(() => {
    // In mock mode the brief fixture follows the interface language (or ?mock=); the real API has no such parameter yet.
    const api = createClient({ baseUrl: config.apiBase, mock: config.mock, lang, mockBrief: pickMockBrief(window.location.search, lang) });
    setRegion(''); // region names come in the brief's language, so a language change clears the choice
    let current = true;
    Promise.all([api.getBrief(), api.getStatus()]).then(
      ([brief, status]) => current && setData({ brief, status }),
      () => current && setData('failed'),
    );
    return () => {
      current = false;
    };
  }, [lang, setRegion]);

  const toggleTheme = () => {
    const next = theme === 'dark' ? 'light' : 'dark';
    document.documentElement.dataset.theme = next;
    setTheme(next);
    try {
      localStorage.setItem('dp-theme', next);
    } catch {}
  };

  // The status API sends one label per source, in one language; the interface names the known sources itself.
  const sourceLabel = (s: { name: string; label: string }) => (t as Record<string, string>)[`src_${s.name}`] ?? s.label;
  const loaded = data && data !== 'failed' ? data : null;
  // No fixture lists the regions, so the select offers the ones named in the alerts.
  const regions = [...new Set(loaded?.brief.alerts.map((a) => a.scope.region).filter((r): r is string => !!r))];

  return (
    <header className="topbar">
      <span className="date">
        {loaded ? <time dateTime={loaded.brief.run_date}>{formatBriefDate(loaded.brief.run_date, lang)}</time> : data === 'failed' ? '' : t.loading}
      </span>
      <select className="select" aria-label={t.region} value={regions.includes(region) ? region : ''} onChange={(e) => setRegion(e.target.value)}>
        <option value="">{t.allRegions}</option>
        {regions.map((r) => (
          <option key={r} value={r}>
            {regionLabel(r, lang)}
          </option>
        ))}
      </select>
      <div className="topbar-sources">
        {loaded && <span>{loaded.status.sources.map((s) => `${sourceLabel(s)} ${t.through} ${formatThrough(s.through, lang)}`).join(' · ')}</span>}
        {loaded && (
          <span className={loaded.brief.data_error ? 'err' : undefined}>
            {loaded.brief.data_error ? `${t.dataError}: ${loaded.brief.data_error.detail}` : t.noDataErrors}
          </span>
        )}
        {data === 'failed' && <span className="err">{t.loadFailed}</span>}
      </div>
      <div className="topbar-end">
        {config.mock && <span className="chip">{t.syntheticData}</span>}
        <div className="seg" role="group" aria-label={t.language}>
          {(['en', 'vi'] as const).map((l) => (
            <button key={l} type="button" className="btn" lang={l} aria-pressed={lang === l} onClick={() => setLang(l)}>
              {l.toUpperCase()}
            </button>
          ))}
        </div>
        <button type="button" className="btn" aria-label={theme === 'dark' ? t.themeToLight : t.themeToDark} onClick={toggleTheme}>
          {theme === 'dark' ? <SunIcon /> : <MoonIcon />}
        </button>
      </div>
    </header>
  );
}
