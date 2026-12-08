<script lang="ts">
  import type { Snippet } from 'svelte';
  import type { HTMLButtonAttributes } from 'svelte/elements';

  let {
    children,
    variant = 'primary',
    icon = false,
    busy = false,
    disabled,
    type = 'button',
    class: className = '',
    ...attributes
  }: HTMLButtonAttributes & {
    children: Snippet;
    variant?: 'primary' | 'secondary' | 'quiet' | 'destructive';
    icon?: boolean;
    busy?: boolean;
  } = $props();
</script>

<button
  {...attributes}
  {type}
  disabled={disabled || busy}
  aria-busy={busy || undefined}
  class="ui-button {className}"
  data-variant={variant}
  class:icon-button={icon}
>
  {@render children()}
</button>
