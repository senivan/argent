<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import { resourceKeys, resources } from '$lib/catalogue';
  import type { LayoutProps } from './$types';

  let { children }: LayoutProps = $props();
</script>

<div class="catalogue">
  <nav class="catalogue-nav" aria-label="Catalogue sections">
    {#each resourceKeys as resource (resource)}
      <a
        href={resolve('/catalogue/[resource]', { resource })}
        aria-current={page.params.resource === resource ? 'true' : undefined}
        >{resources[resource].label}</a
      >
    {/each}
  </nav>
  {@render children()}
</div>
