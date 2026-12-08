<script lang="ts">
  import type { Snippet } from 'svelte';
  let { selected, children }: { selected: number; children: Snippet } =
    $props();
</script>

<div class="bulk-actions" aria-label="Bulk actions">
  <span role="status">{selected} selected</span>
  {@render children()}
</div>
