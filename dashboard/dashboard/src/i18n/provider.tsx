'use client';
import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from 'react';
import type { Lang } from '../api/types';
import { commonEn, type Common } from './common.en';
import { commonVi } from './common.vi';

// `t` holds the shared labels only. A screen adds its own with `useScreen`, from its own `<screen>.en.ts` and `.vi.ts`.
const dictionaries: Record<Lang, Common> = { en: commonEn, vi: commonVi };
const I18n = createContext<{ lang: Lang; setLang: (l: Lang) => void; t: Common }>({ lang: 'en', setLang: () => {}, t: commonEn });

export function I18nProvider({ children }: { children: ReactNode }) {
  const [lang, setLangState] = useState<Lang>('en');
  const apply = (l: Lang) => {
    setLangState(l);
    document.documentElement.lang = l;
  };
  // The saved language is read after mount, so the static page and the first render always match.
  useEffect(() => {
    try {
      if (localStorage.getItem('dp-lang') === 'vi') apply('vi');
    } catch {}
  }, []);
  const setLang = (l: Lang) => {
    apply(l);
    try {
      localStorage.setItem('dp-lang', l);
    } catch {}
  };
  return <I18n.Provider value={{ lang, setLang, t: dictionaries[lang] }}>{children}</I18n.Provider>;
}

export const useI18n = () => useContext(I18n);

/** The shared labels plus those of one screen, in the current language. Pass the screen's two dictionaries. */
export function useScreen<D extends Record<string, string>>(en: D, vi: D) {
  const { lang, t } = useI18n();
  const merged = useMemo(() => ({ ...t, ...(lang === 'vi' ? vi : en) }), [lang, t, en, vi]);
  return { lang, t: merged };
}
