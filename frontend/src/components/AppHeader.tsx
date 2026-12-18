/** Carbon UI shell header with navigation, language and theme switches. */

import {
  Header,
  HeaderGlobalBar,
  HeaderGlobalAction,
  HeaderName,
  HeaderNavigation,
} from '@carbon/react'
import { Asleep, Light, Translate } from '@carbon/icons-react'
import { Link, useLocation } from 'react-router-dom'
import { useLanguage } from '../i18n/LanguageContext'
import type { TranslationKey } from '../i18n/strings'

interface AppHeaderProps {
  theme: 'white' | 'g100'
  onToggleTheme: () => void
}

const NAV_ITEMS: ReadonlyArray<{ to: string; key: TranslationKey }> = [
  { to: '/', key: 'nav.dashboard' },
  { to: '/authentication', key: 'nav.authentication' },
  { to: '/questions', key: 'nav.qa' },
  { to: '/visualizer', key: 'nav.visualizer' },
  { to: '/executions', key: 'nav.executions' },
  { to: '/learning', key: 'nav.learning' },
]

export function AppHeader({ theme, onToggleTheme }: AppHeaderProps) {
  const { t, toggleLang, lang } = useLanguage()
  const location = useLocation()

  return (
    <Header aria-label={t('app.title')}>
      <HeaderName as={Link} to="/" prefix="IBM">
        {t('app.title')}
      </HeaderName>
      <HeaderNavigation aria-label={t('app.title')}>
        {NAV_ITEMS.map((item) => (
          <Link
            key={item.to}
            to={item.to}
            className={
              'cds--header__menu-item' +
              (location.pathname === item.to ? ' cds--header__menu-item--current' : '')
            }
          >
            <span className="cds--text-truncate--end">{t(item.key)}</span>
          </Link>
        ))}
      </HeaderNavigation>
      <HeaderGlobalBar>
        <HeaderGlobalAction
          aria-label={lang === 'ar' ? 'Switch to English' : 'التبديل إلى العربية'}
          onClick={toggleLang}
          tooltipAlignment="end"
        >
          <Translate size={20} />
        </HeaderGlobalAction>
        <HeaderGlobalAction
          aria-label={theme === 'white' ? 'Switch to dark theme' : 'Switch to light theme'}
          onClick={onToggleTheme}
          tooltipAlignment="end"
        >
          {theme === 'white' ? <Asleep size={20} /> : <Light size={20} />}
        </HeaderGlobalAction>
      </HeaderGlobalBar>
    </Header>
  )
}
