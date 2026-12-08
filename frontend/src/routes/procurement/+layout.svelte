<script lang="ts">
  import { page } from '$app/state';
  import { resolve } from '$app/paths';
  import type { LayoutProps } from './$types';

  let { children }: LayoutProps = $props();
</script>

<div class="catalogue">
  <nav class="catalogue-nav" aria-label="Procurement">
    <a
      href={resolve('/procurement')}
      aria-current={page.route.id === '/procurement' ? 'page' : undefined}
      >Purchase orders</a
    >
    <a
      href={resolve('/procurement/expenditure')}
      aria-current={page.route.id === '/procurement/expenditure'
        ? 'page'
        : undefined}>Expenditure</a
    >
  </nav>
  {@render children()}
</div>
