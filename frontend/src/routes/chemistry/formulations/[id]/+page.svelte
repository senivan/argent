<script lang="ts">
  import { resolve } from '$app/paths';
  import { measures } from '$lib/chemistry/types';
  import { methodLabels } from '$lib/solutions/types';
  import { decimal } from '$lib/operations';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  let addSteps = $state(0);
  let addSources = $state(0);
  let method = $derived(form?.values?.method ?? 'measured_ingredients');
  const value = (key: string) => form?.values?.[key] ?? '';
  function count(key: string, initial: number, added: number, limit: number) {
    const saved = Object.keys(form?.values ?? {})
      .filter((name) => name.startsWith(key))
      .map((name) => Number(name.split('_').at(-1)) + 1);
    return Math.min(limit, Math.max(initial, ...saved) + added);
  }
</script>

<svelte:head><title>{data.record.name} | Argent</title></svelte:head>
<PageHeader
  title={data.record.name}
  description={`${data.record.purpose} solution`}
>
  {#snippet actions()}
    <a
      class="ui-button"
      href={resolve('/chemistry/formulations/[id]?publish=1', {
        id: data.record.id,
      })}>Publish a version</a
    >
  {/snippet}
</PageHeader>
{#if data.record.description}<p>{data.record.description}</p>{/if}
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>{/if}
{#if data.publish}
  <form method="POST" class="editor catalogue-panel">
    <input
      type="hidden"
      name="request_id"
      value={form?.values?.request_id ?? data.requestId}
    />
    <SectionHeader
      title="Publish a formulation version"
      description="Review the source and recorded quantities before publishing. Published versions are immutable."
    />
    <div class="form-grid">
      <label
        >Output chemical SKU<select
          name="output_product_id"
          required
          value={value('output_product_id')}
        >
          <option value="">Select the prepared solution SKU</option>
          {#each data.products.filter((product) => product.purchasing_unit !== 'package') as product (product.product_id)}
            <option value={product.product_id}
              >{product.product_name} · {product.purchasing_unit}</option
            >
          {/each}
        </select></label
      >
      <label
        >Reference final quantity<input
          type="number"
          min=".000001"
          step=".000001"
          name="target_quantity"
          required
          value={value('target_quantity')}
        /></label
      >
      <label
        >Final unit<select
          name="target_unit"
          required
          value={value('target_unit')}
        >
          <option value="">Select the exact output unit</option>
          {#each measures as unit (unit)}<option value={unit}>{unit}</option
            >{/each}
        </select></label
      >
      <label
        >Preparation method<select name="method" bind:value={method}>
          {#each Object.entries(methodLabels) as [code, label] (code)}<option
              value={code}>{label}</option
            >{/each}
        </select></label
      >
      {#if method.startsWith('concentrate_')}
        <label
          >Concentrate parts<input
            type="number"
            min=".000001"
            step=".000001"
            name="ratio_first"
            required
            value={value('ratio_first')}
          /></label
        >
        <label
          >{method === 'concentrate_to_water'
            ? 'Water parts'
            : 'Final volume parts'}
          <input
            type="number"
            min=".000001"
            step=".000001"
            name="ratio_second"
            required
            value={value('ratio_second')}
          />
        </label>
      {/if}
      <label
        >Minimum temperature (°C)<input
          type="number"
          step=".01"
          name="minimum_temperature_c"
          value={value('minimum_temperature_c')}
        /></label
      >
      <label
        >Maximum temperature (°C)<input
          type="number"
          step=".01"
          name="maximum_temperature_c"
          value={value('maximum_temperature_c')}
        /></label
      >
    </div>
    <label
      >Documented preparation order<textarea
        name="preparation_notes"
        required
        value={value('preparation_notes')}
      ></textarea></label
    >
    <label
      >Known operating constraints<textarea
        name="constraints"
        value={value('constraints')}
      ></textarea></label
    >
    <label
      >Revision notes<textarea
        name="revision_notes"
        value={value('revision_notes')}
      ></textarea></label
    >
    <SectionHeader title="Ingredients in preparation order" />
    {#if method.startsWith('concentrate_')}<p>
        Record concentrate first, then water. For final-volume preparation,
        select top-up and leave its planned quantity blank.
      </p>{/if}
    {#each Array(count('product_', 2, addSteps, 40)).keys() as index (index)}
      <fieldset class="ops-fieldset">
        <legend>Step {index + 1}</legend>
        <div class="form-grid">
          <label
            >Chemical SKU<select
              name={`product_${index}`}
              value={value(`product_${index}`)}
            >
              <option value="">Unused row</option>
              {#each data.products as product (product.product_id)}<option
                  value={product.product_id}
                  >{product.product_name} · {product.purchasing_unit}</option
                >{/each}
            </select></label
          >
          <label
            >Measure<select
              name={`measure_${index}`}
              value={value(`measure_${index}`) || 'fixed'}
            >
              <option value="fixed">Fixed amount</option><option
                value="top_up_to_final_volume">Top up to final volume</option
              >
            </select></label
          >
          <label
            >Reference quantity<input
              type="number"
              min=".000001"
              step=".000001"
              name={`quantity_${index}`}
              value={value(`quantity_${index}`)}
            /></label
          >
          <label
            >Ingredient unit<select
              name={`unit_${index}`}
              value={value(`unit_${index}`)}
            >
              <option value="">Select a unit</option>
              {#each measures as unit (unit)}<option value={unit}>{unit}</option
                >{/each}
            </select></label
          >
          <label
            >Step instruction<input
              name={`instruction_${index}`}
              value={value(`instruction_${index}`)}
            /></label
          >
        </div>
      </fieldset>
    {/each}
    {#if count('product_', 2, addSteps, 40) < 40}<button
        type="button"
        class="secondary"
        onclick={() => (addSteps += 1)}>Add ingredient step</button
      >{/if}
    <SectionHeader title="Source references" />
    {#each Array(count('citation_', 1, addSources, 10)).keys() as index (index)}
      <div class="form-grid">
        <label
          >Reference citation<input
            name={`citation_${index}`}
            required={index === 0}
            value={value(`citation_${index}`)}
          /></label
        >
        <label
          >Reference URL<input
            type="url"
            name={`source_${index}`}
            value={value(`source_${index}`)}
          /></label
        >
      </div>
    {/each}
    {#if count('citation_', 1, addSources, 10) < 10}<button
        type="button"
        class="secondary"
        onclick={() => (addSources += 1)}>Add source</button
      >{/if}
    <button type="submit">Confirm publication</button>
  </form>
{/if}
<section class="catalogue-panel">
  <SectionHeader title="Published versions" />
  <ul class="record-list">
    {#each data.versions as version (version.id)}
      <li>
        <a href={resolve('/chemistry/versions/[id]', { id: version.id })}
          >Version {version.revision}</a
        >
        <div class="record-meta">
          <span>{decimal(version.target_quantity)} {version.target_unit}</span
          ><span>{version.published_at}</span><span>{version.published_by}</span
          >
        </div>
        {#if version.revision_notes}<p>{version.revision_notes}</p>{/if}
      </li>
    {:else}<li>No version has been published.</li>{/each}
  </ul>
</section>
