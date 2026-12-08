<script lang="ts">
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
</script>

<svelte:head><title>Overview | Argent</title></svelte:head>

<div class="page-stack">
  <PageHeader title="Laboratory overview" />
  <section class="catalogue-panel">
    <SectionHeader title="Service health" />
    <div class="inline-actions">
      <span>Backend API</span>
      <StatusMark
        label={data.backendHealthy ? 'Online' : 'Unavailable'}
        tone={data.backendHealthy ? 'success' : 'danger'}
      />
    </div>
  </section>
</div>
