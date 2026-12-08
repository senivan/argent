<script lang="ts">
  import {
    Circle,
    CircleAlert,
    CircleCheck,
    CircleX,
    Info,
  } from '@lucide/svelte';
  const icons = {
    neutral: Circle,
    success: CircleCheck,
    warning: CircleAlert,
    danger: CircleX,
    info: Info,
  };
  let {
    label,
    tone = 'neutral',
  }: { label: string; tone?: keyof typeof icons } = $props();
  const Icon = $derived(icons[tone]);
</script>

<span class="status-mark" data-tone={tone}
  ><Icon size={16} aria-hidden="true" /><span>{label}</span></span
>
