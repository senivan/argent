<script lang="ts">
  import type { Snippet } from 'svelte';
  import Button from './Button.svelte';
  let { children }: { children: Snippet } = $props();
</script>

<form method="GET" class="filters catalogue-panel">
  {@render children()}
  <Button type="submit">Apply filters</Button>
</form>
