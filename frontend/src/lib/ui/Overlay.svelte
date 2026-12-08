<script lang="ts">
  import type { Snippet } from 'svelte';
  import Button from './Button.svelte';
  let {
    title,
    description,
    open = $bindable(false),
    drawer = false,
    children,
  }: {
    title: string;
    description?: string;
    open?: boolean;
    drawer?: boolean;
    children: Snippet;
  } = $props();
  let dialog: HTMLDialogElement;
  const id = $props.id();

  $effect(() => {
    if (open && !dialog.open) dialog.showModal();
    else if (!open && dialog.open) dialog.close();
  });
</script>

<dialog
  bind:this={dialog}
  class="overlay"
  class:drawer
  aria-labelledby="{id}-title"
  aria-describedby={description ? `${id}-description` : undefined}
  onclose={() => (open = false)}
>
  <header>
    <h2 id="{id}-title">{title}</h2>
    {#if description}<p id="{id}-description">{description}</p>{/if}
  </header>
  {@render children()}
  <form method="dialog">
    <Button variant="secondary" type="submit">Close</Button>
  </form>
</dialog>
