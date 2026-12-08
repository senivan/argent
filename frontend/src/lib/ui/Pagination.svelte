<script lang="ts">
  import type { Snippet } from 'svelte';
  let {
    total,
    offset,
    limit,
    label = 'Results pages',
    previous,
    next,
  }: {
    total: number;
    offset: number;
    limit: number;
    label?: string;
    previous?: Snippet;
    next?: Snippet;
  } = $props();
</script>

<nav class="pagination" aria-label={label}>
  {#if offset > 0 && previous}{@render previous()}{/if}
  <span class="muted technical"
    >{total
      ? `${Math.min(offset + 1, total)}–${Math.min(offset + limit, total)} of ${total}`
      : '0 results'}</span
  >
  {#if offset + limit < total && next}{@render next()}{/if}
</nav>
