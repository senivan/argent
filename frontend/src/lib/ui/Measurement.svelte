<script lang="ts">
  let {
    value,
    unit,
    state,
    large = false,
  }: {
    value: string | null;
    unit: string;
    state: 'Measured' | 'Calculated' | 'Target' | 'Stale' | 'Historical';
    large?: boolean;
  } = $props();
</script>

<div>
  {#if value === null}
    <span class="muted">Unknown ({unit})</span>
  {:else}
    <span class="reading" class:large>{value}&nbsp;{unit}</span>
    <small>{state}</small>
  {/if}
</div>
