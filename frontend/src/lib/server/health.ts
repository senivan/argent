export async function isBackendHealthy(
  fetcher: typeof fetch,
  baseUrl: string,
): Promise<boolean> {
  try {
    const response = await fetcher(new URL('/health', baseUrl), {
      signal: AbortSignal.timeout(2_000),
    });
    return response.ok && (await response.json())?.status === 'ok';
  } catch {
    return false;
  }
}
