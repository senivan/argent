<script lang="ts">
  import { page } from '$app/state';
  import { resolve } from '$app/paths';
  import type { LayoutProps } from './$types';

  let { children }: LayoutProps = $props();
</script>

<div class="catalogue">
  <nav class="catalogue-nav" aria-label="Inventory">
    <a
      href={resolve('/inventory')}
      aria-current={page.route.id === '/inventory' ? 'page' : undefined}
      >Stock</a
    >
    <a
      href={resolve('/inventory/locations')}
      aria-current={page.route.id === '/inventory/locations'
        ? 'page'
        : undefined}>Storage locations</a
    >
    <a
      href={resolve('/inventory/movements')}
      aria-current={page.route.id === '/inventory/movements'
        ? 'page'
        : undefined}>Movement history</a
    >
    <a href={resolve('/chemistry?view=stock')}>Chemical stock</a>
  </nav>
  {@render children()}
</div>
