import { describe, it, expect, vi } from 'vitest';
vi.mock('$env/dynamic/private', () => ({
  env: { ARGENT_MEDIA_TOKEN: 'synthetic-test-token' },
}));
import { mediaAuthenticated, mediaSession } from './media';
describe('private media sessions', () => {
  it('accepts a signed current session and rejects forged or expired sessions', () => {
    const timestamp = String(Date.now());
    expect(mediaAuthenticated(timestamp + '.' + mediaSession(timestamp))).toBe(
      true,
    );
    expect(mediaAuthenticated(timestamp + '.' + 'a'.repeat(64))).toBe(false);
    expect(mediaAuthenticated(timestamp + '.' + 'é'.repeat(64))).toBe(false);
    const expired = String(Date.now() - 9 * 60 * 60 * 1000);
    expect(mediaAuthenticated(expired + '.' + mediaSession(expired))).toBe(
      false,
    );
    expect(mediaAuthenticated(undefined)).toBe(false);
  });
});
