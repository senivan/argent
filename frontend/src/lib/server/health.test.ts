import { describe, expect, it, vi } from 'vitest';
import { isBackendHealthy } from './health';

const baseUrl = 'http://backend:8000';

describe('isBackendHealthy', () => {
  it('requests the backend health endpoint', async () => {
    const fetcher = vi
      .fn<typeof fetch>()
      .mockResolvedValue(Response.json({ status: 'ok' }));

    expect(await isBackendHealthy(fetcher, baseUrl)).toBe(true);
    expect(fetcher).toHaveBeenCalledWith(new URL('/health', baseUrl), {
      signal: expect.any(AbortSignal),
    });
  });

  it.each([
    ['a service error', () => new Response(null, { status: 503 })],
    ['invalid JSON', () => new Response('not JSON')],
    ['an unexpected status', () => Response.json({ status: 'unknown' })],
  ])(
    'reports the backend unavailable after %s',
    async (_description, response) => {
      const fetcher = vi.fn<typeof fetch>().mockResolvedValue(response());

      expect(await isBackendHealthy(fetcher, baseUrl)).toBe(false);
    },
  );

  it('handles network failures', async () => {
    const fetcher = vi
      .fn<typeof fetch>()
      .mockRejectedValue(new Error('Connection refused'));

    expect(await isBackendHealthy(fetcher, baseUrl)).toBe(false);
  });
});
