<script lang="ts">
  import type { Snippet } from 'svelte';
  import {
    CircleAlert,
    Database,
    LoaderCircle,
    LockKeyhole,
    WifiOff,
  } from '@lucide/svelte';
  const states = {
    loading: { icon: LoaderCircle, tone: 'info' },
    empty: { icon: Database, tone: 'neutral' },
    error: { icon: CircleAlert, tone: 'danger' },
    denied: { icon: LockKeyhole, tone: 'warning' },
    offline: { icon: WifiOff, tone: 'warning' },
  };
  let {
    kind,
    title,
    description,
    actions,
  }: {
    kind: keyof typeof states;
    title: string;
    description?: string;
    actions?: Snippet;
  } = $props();
  const Icon = $derived(states[kind].icon);
</script>

<div
  class="state-view"
  data-tone={states[kind].tone}
  role={kind === 'loading' ? 'status' : undefined}
>
  <div class="inline-actions">
    <Icon size={16} aria-hidden="true" /><strong>{title}</strong>
  </div>
  {#if description}<p>{description}</p>{/if}
  {#if actions}<div class="state-actions inline-actions">
      {@render actions()}
    </div>{/if}
</div>
