<script lang="ts">
  import type { Snippet } from 'svelte';
  let {
    fields,
  }: {
    fields: Array<{
      label: string;
      value?: string | null;
      technical?: boolean;
      content?: Snippet;
    }>;
  } = $props();
</script>

<dl class="detail-fields">
  {#each fields as field (field.label)}
    <div>
      <dt>{field.label}</dt>
      <dd class:technical={field.technical}>
        {#if field.content}{@render field.content()}
        {:else if field.value}{field.value}
        {:else}<span class="muted">Unknown</span>{/if}
      </dd>
    </div>
  {/each}
</dl>
