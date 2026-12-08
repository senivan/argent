<script lang="ts">
  import type { Snippet } from 'svelte';
  import { CircleAlert, CircleCheck, CircleX, Info } from '@lucide/svelte';
  const icons = {
    info: Info,
    success: CircleCheck,
    warning: CircleAlert,
    danger: CircleX,
  };
  let {
    children,
    tone = 'info',
    announce = false,
  }: {
    children: Snippet;
    tone?: keyof typeof icons;
    announce?: boolean;
  } = $props();
  const Icon = $derived(icons[tone]);
</script>

<div
  class="notice"
  data-tone={tone}
  role={announce ? (tone === 'danger' ? 'alert' : 'status') : undefined}
>
  <Icon size={16} aria-hidden="true" />
  <div>{@render children()}</div>
</div>
