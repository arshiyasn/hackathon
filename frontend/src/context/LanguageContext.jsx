import { createContext, useContext, useMemo, useState } from 'react';
import { translate } from '../utils/i18n';

const LanguageContext = createContext({
  lang: 'en',
  setLang: () => {},
  t: (k) => k,
});

export function LanguageProvider({ children }) {
  const [lang, setLangState] = useState(() => {
    try {
      return localStorage.getItem('civicfix_lang') === 'te' ? 'te' : 'en';
    } catch {
      return 'en';
    }
  });

  const setLang = (next) => {
    const safe = next === 'te' ? 'te' : 'en';
    setLangState(safe);
    try {
      localStorage.setItem('civicfix_lang', safe);
    } catch {
      // ignore storage errors
    }
  };

  const value = useMemo(
    () => ({ lang, setLang, t: (key) => translate(lang, key) }),
    [lang]
  );

  return <LanguageContext.Provider value={value}>{children}</LanguageContext.Provider>;
}

export function useLanguage() {
  return useContext(LanguageContext);
}
