<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import type { LayoutProps } from './$types';

  let { children }: LayoutProps = $props();
  const path = $derived(page.url.pathname);
  const view = $derived(page.url.searchParams.get('view'));
</script>

<div class="catalogue">
  <nav class="catalogue-nav" aria-label="Film laboratory">
    <a
      href={resolve('/film')}
      aria-current={path === '/film' && !view ? 'page' : undefined}>Rolls</a
    >
    <a
      href={resolve('/film?view=fridge')}
      aria-current={view === 'fridge' ? 'page' : undefined}>Refrigerator</a
    >
    <a
      href={resolve('/film?view=queue')}
      aria-current={view === 'queue' ? 'page' : undefined}>Development queue</a
    >
    <a
      href={resolve('/film/lab/[section]', { section: 'cameras' })}
      aria-current={page.params.section === 'cameras' ? 'page' : undefined}
      >Cameras</a
    >
    <a
      href={resolve('/film/lab/[section]', { section: 'equipment' })}
      aria-current={page.params.section === 'equipment' ? 'page' : undefined}
      >Equipment</a
    >
    <a
      href={resolve('/film/lab/[section]', { section: 'storage' })}
      aria-current={page.params.section === 'storage' ? 'page' : undefined}
      >Containers</a
    >
    <a
      href={resolve('/film/lab/[section]', { section: 'projects' })}
      aria-current={page.params.section === 'projects' ? 'page' : undefined}
      >Projects</a
    >
    <a
      href={resolve('/film/lab/[section]', { section: 'archive' })}
      aria-current={page.params.section === 'archive' ? 'page' : undefined}
      >Negative archive</a
    >
  </nav>
  {@render children()}
</div>
