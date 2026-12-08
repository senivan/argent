<script lang="ts">
  import type { Field, References } from '$lib/catalogue';

  let {
    field,
    references,
    value = '',
    name = field.name,
    filter = false,
    readOnly = false,
  }: {
    field: Field;
    references: References;
    value?: string;
    name?: string;
    filter?: boolean;
    readOnly?: boolean;
  } = $props();

  const options = $derived(
    field.reference ? (references[field.reference] ?? []) : field.options,
  );
</script>

<label>
  <span>{field.label}</span>
  {#if options}
    <select
      {name}
      {value}
      required={!filter && field.required}
      disabled={readOnly}
    >
      <option value=""
        >{filter ? 'All' : field.required ? 'Select…' : 'None'}</option
      >
      {#each options as choice (choice.value)}
        <option value={choice.value}>{choice.label}</option>
      {/each}
    </select>
    {#if readOnly}
      <input type="hidden" {name} {value} />
    {/if}
  {:else if field.type === 'textarea'}
    <textarea {name} {value} rows="3" required={field.required}></textarea>
  {:else}
    <input
      {name}
      type={field.type ?? 'text'}
      {value}
      required={!filter && field.required}
      step={field.step}
      min={field.min}
    />
  {/if}
  {#if field.hint && !filter}
    <small>{field.hint}</small>
  {/if}
</label>
