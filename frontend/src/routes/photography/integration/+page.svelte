<script lang="ts">
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data }: PageProps = $props();
</script>

<PageHeader title="Immich integration" />
<p>
  Connection {data.diagnostics.reachable ? 'reachable' : 'unavailable'} · API key
  {data.diagnostics.configured ? 'configured server-side' : 'missing'}
</p>
<p>
  Server version {data.diagnostics.version ?? 'Unknown'} · Verified contract {data
    .diagnostics.contract ?? 'v3.4.2'}
</p>
{#if data.diagnostics.error}<Notice tone="warning"
    >{data.diagnostics.error}</Notice
  >{/if}
<p>
  Configure ARGENT_IMMICH_URL and IMMICH_API_KEY in the server environment, then
  recreate the backend. Media access uses the separate ARGENT_MEDIA_PASSWORD.
</p>
<form method="GET"><button>Test connection again</button></form>

<form method="POST" action={resolve('/photography/logout')}>
  <button data-variant="secondary">Sign out of media workspace</button>
</form>
