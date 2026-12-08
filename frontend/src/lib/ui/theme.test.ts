import { afterEach, describe, expect, it, vi } from 'vitest';
import { applyTheme, readTheme, saveTheme } from './theme';

afterEach(() => vi.unstubAllGlobals());

describe('workspace theme preference', () => {
  it('follows the system when no recognised preference is stored', () => {
    vi.stubGlobal('localStorage', { getItem: () => 'obsolete' });
    const dataset: Record<string, string> = {};
    vi.stubGlobal('document', { documentElement: { dataset } });

    expect(readTheme()).toBe('system');
    applyTheme('system', true);
    expect(dataset.theme).toBe('instrument');
    applyTheme('system', false);
    expect(dataset.theme).toBe('archive');
  });

  it('persists explicit choices and clears them when System is chosen', () => {
    const storage = new Map<string, string>();
    vi.stubGlobal('localStorage', {
      getItem: storage.get.bind(storage),
      setItem: storage.set.bind(storage),
      removeItem: storage.delete.bind(storage),
    });
    const dataset: Record<string, string> = {};
    vi.stubGlobal('document', { documentElement: { dataset } });

    saveTheme('archive');
    expect(readTheme()).toBe('archive');
    applyTheme(readTheme(), true);
    expect(dataset.theme).toBe('archive');
    saveTheme('system');
    expect(readTheme()).toBe('system');
  });

  it('remains usable when browser storage is blocked', () => {
    vi.stubGlobal('localStorage', {
      getItem: () => {
        throw new Error('blocked');
      },
      setItem: () => {
        throw new Error('blocked');
      },
    });
    expect(readTheme()).toBe('system');
    expect(() => saveTheme('instrument')).not.toThrow();
  });
});
