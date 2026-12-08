export type Theme = 'system' | 'archive' | 'instrument';

export function readTheme(): Theme {
  try {
    const value = localStorage.getItem('argent-theme');
    if (value === 'archive' || value === 'instrument') return value;
  } catch {
    // Theme switching still works when storage is unavailable.
  }
  return 'system';
}

export function applyTheme(theme: Theme, systemDark: boolean) {
  document.documentElement.dataset.theme =
    theme === 'system' ? (systemDark ? 'instrument' : 'archive') : theme;
}

export function saveTheme(theme: Theme) {
  try {
    if (theme === 'system') localStorage.removeItem('argent-theme');
    else localStorage.setItem('argent-theme', theme);
  } catch {
    // Keep the current selection for this page.
  }
}
