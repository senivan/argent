<script lang="ts">
  import type { Snippet } from 'svelte';
  import Button from './Button.svelte';
  let {
    children,
    submitLabel = 'Apply filters',
  }: { children: Snippet; submitLabel?: string } = $props();
</script>

<form method="GET" class="filters catalogue-panel">
  {@render children()}
  <Button type="submit">{submitLabel}</Button>
</form>
