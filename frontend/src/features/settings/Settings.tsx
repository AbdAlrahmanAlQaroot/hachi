// Settings shell: /settings
//
// A sectioned settings area: a side menu (vertical rail on desktop, a horizontal
// tab strip on phones and tablets) switches between focused panels. Each section is a
// self-contained component that reads/writes the store and gateway directly, so
// every change saves on its own. There is no page-level "Save".

import { useLocation, useNavigate } from '@tanstack/react-router';
import { useEffect } from 'react';
import { loadConfig } from '../../lib/data/domains/config';
import { useMediaQuery } from '../../lib/hooks/useMediaQuery';
import { SettingsNav, SETTINGS_SECTIONS } from './components/SettingsNav';
import GeneralSection from './components/sections/GeneralSection';
import PermissionsSection from './components/sections/PermissionsSection';
import SpendSection from './components/sections/SpendSection';
import ProviderSettings from './components/ProviderSettings';
import VoiceSettings from './components/VoiceSettings';
import styles from './Settings.module.css';

const VALID_SECTIONS = new Set(SETTINGS_SECTIONS.map((s) => s.key));

function renderSection(section: string) {
  switch (section) {
    case 'permissions':
      return <PermissionsSection />;
    case 'spend':
      return <SpendSection />;
    case 'models':
      return <ProviderSettings />;
    case 'voice':
      return <VoiceSettings />;
    default:
      return <GeneralSection />;
  }
}

export function Settings() {
  const isCompact = useMediaQuery('(max-width: 64rem)');
  const navigate = useNavigate();
  const hash = useLocation({ select: (location) => location.hash });
  const section = VALID_SECTIONS.has(hash) ? hash : 'general';

  // Load config from gateway on mount (idempotent; also runs on app boot).
  useEffect(() => {
    void loadConfig();
  }, []);

  function selectSection(key: string) {
    void navigate({ hash: key, replace: true });
  }

  const header = (
    <div className={styles.header}>
      <h1 className={styles.title}>Settings</h1>
    </div>
  );

  if (isCompact) {
    return (
      <div className={styles.mobilePage}>
        {header}
        <div className={['hachi-scroll', styles.mobileScroll].filter(Boolean).join(' ')}>
          <div className={styles.mobileNav}>
            <SettingsNav active={section} onSelect={selectSection} orientation="horizontal" />
          </div>
          <div className={styles.mobileBody}>{renderSection(section)}</div>
        </div>
      </div>
    );
  }

  return (
    <div className={styles.page}>
      {header}
      <div className={styles.body}>
        <aside className={['hachi-scroll', styles.rail].filter(Boolean).join(' ')}>
          <SettingsNav active={section} onSelect={selectSection} orientation="vertical" />
        </aside>
        <div className={['hachi-scroll', styles.content].filter(Boolean).join(' ')}>
          <div className={styles.sectionColumn}>{renderSection(section)}</div>
        </div>
      </div>
    </div>
  );
}
