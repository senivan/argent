<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import type { LayoutProps } from './$types';
  let { children }: LayoutProps = $props();
  const view = $derived(
    page.params.resource ?? page.url.searchParams.get('view') ?? 'products',
  );
</script>

<div class="catalogue">
  <nav class="catalogue-nav" aria-label="Chemistry">
    <a
      href={resolve('/chemistry')}
      aria-current={view === 'products' && page.route.id === '/chemistry'
        ? 'page'
        : undefined}>Chemical catalogue</a
    >
    <a
      href={resolve('/chemistry?view=substances')}
      aria-current={view === 'substances' ? 'page' : undefined}>Substances</a
    >
    <a
      href={resolve('/chemistry?view=stock')}
      aria-current={view === 'stock' || view === 'lots' ? 'page' : undefined}
      >Chemical stock</a
    >
    <a
      href={resolve('/chemistry?view=containers')}
      aria-current={view === 'containers' ? 'page' : undefined}
      >Storage containers</a
    >
    <a
      href={resolve('/chemistry/formulations')}
      aria-current={page.route.id?.startsWith('/chemistry/formulations') ||
      page.route.id?.startsWith('/chemistry/versions')
        ? 'location'
        : undefined}>Formulations</a
    >
    <a
      href={resolve('/chemistry/solutions')}
      aria-current={page.route.id?.startsWith('/chemistry/solutions')
        ? 'location'
        : undefined}>Prepared solutions</a
    >
    <a href={resolve('/chemistry/recipes')}>Development recipes</a>
    <a href={resolve('/chemistry/batches')}>Development batches</a>
  </nav>
  {@render children()}
</div>
