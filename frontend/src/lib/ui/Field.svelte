<script lang="ts">
  import type { Snippet } from 'svelte';
  let {
    label,
    hint,
    error,
    required = false,
    control,
  }: {
    label: string;
    hint?: string;
    error?: string;
    required?: boolean;
    control: Snippet<
      [
        {
          id: string;
          'aria-describedby'?: string;
          'aria-invalid'?: true;
          required: boolean;
        },
      ]
    >;
  } = $props();
  const id = $props.id();
  const describedBy = $derived(
    [hint && `${id}-hint`, error && `${id}-error`].filter(Boolean).join(' ') ||
      undefined,
  );
</script>

<div class="field">
  <label for={id}
    >{label}{#if required}<span aria-hidden="true"> *</span>{/if}</label
  >
  {@render control({
    id,
    'aria-describedby': describedBy,
    'aria-invalid': error ? true : undefined,
    required,
  })}
  {#if hint}<small id="{id}-hint">{hint}</small>{/if}
  {#if error}<small id="{id}-error" class="field-error">{error}</small>{/if}
</div>
