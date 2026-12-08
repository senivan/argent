<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import StateView from '$lib/ui/StateView.svelte';

  const status = $derived(page.status);
  const kind = $derived(
    status === 503
      ? 'offline'
      : status === 403 || status === 401
        ? 'denied'
        : 'error',
  );
  const title = $derived(
    status === 404
      ? 'Page not found'
      : kind === 'offline'
        ? 'Service unavailable'
        : kind === 'denied'
          ? 'Access denied'
          : 'Request failed',
  );
</script>

<svelte:head><title>{title} | Argent</title></svelte:head>
<div class="page-stack">
  <PageHeader {title} />
  <StateView
    {kind}
    title="Could not open this page"
    description={page.error?.message}
  >
    {#snippet actions()}
      <a class="ui-button" data-variant="secondary" href={resolve('/')}
        >Open overview</a
      >
    {/snippet}
  </StateView>
</div>
