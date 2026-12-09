<script lang="ts">
  import { resolve } from '$app/paths';
  import { decimal } from '$lib/operations';
  import { methodLabels, unitLabels } from '$lib/solutions/types';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  let basis = $derived(form?.values?.capacity_basis ?? 'unknown');
  const version = $derived(data.version);
  const value = (key: string) => form?.values?.[key] ?? '';
  const temperature = $derived(
    [
      version.minimum_temperature_c === null
        ? null
        : `Min ${decimal(version.minimum_temperature_c)} °C`,
      version.maximum_temperature_c === null
        ? null
        : `Max ${decimal(version.maximum_temperature_c)} °C`,
    ]
      .filter(Boolean)
      .join(' · '),
  );
</script>

<svelte:head
  ><title
    >{version.formulation_name} · Version {version.revision} | Argent</title
  ></svelte:head
>
<PageHeader
  title={version.formulation_name}
  description={`Published version ${version.revision} · ${version.purpose} solution`}
>
  {#snippet actions()}
    <a
      class="ui-button"
      data-variant="secondary"
      href={resolve('/chemistry/formulations/[id]', {
        id: version.formulation_id,
      })}>Version history</a
    >
  {/snippet}
</PageHeader>
<DetailFields
  fields={[
    { label: 'Method', value: methodLabels[version.method] },
    {
      label: 'Reference yield',
      value: `${decimal(version.target_quantity)} ${version.target_unit}`,
      technical: true,
    },
    {
      label: 'Declared ratio',
      value:
        version.ratio_first && version.ratio_second
          ? `${decimal(version.ratio_first)} : ${decimal(version.ratio_second)}`
          : 'No ratio specified',
      technical: true,
    },
    {
      label: 'Temperature limits',
      value: temperature || null,
      technical: true,
    },
    { label: 'Output SKU', value: version.output_product_name },
    { label: 'Revision notes', value: version.revision_notes },
  ]}
/>
{#if version.constraints}<p>{version.constraints}</p>{/if}
<section class="catalogue-panel">
  <SectionHeader title="Documented preparation" />
  <p>{version.preparation_notes}</p>
  <ul class="record-list">
    {#each version.sources as source, index (index)}
      <li>
        {#if source.url}<a href={source.url} rel="external noreferrer"
            >{source.citation}</a
          >{:else}{source.citation}{/if}
      </li>
    {/each}
  </ul>
</section>
<section class="catalogue-panel editor">
  <SectionHeader
    title="Preparation calculator"
    description="The calculated plan and recorded preparation are separate."
  />
  <FilterBar submitLabel="Calculate">
    {#if data.preparing}<input type="hidden" name="prepare" value="1" />{/if}
    <label
      >Requested batch size ({version.target_unit})
      <input
        name="size"
        type="number"
        min=".000001"
        step=".000001"
        required
        value={data.size}
      />
    </label>
  </FilterBar>
  {#if data.calculationError}<Notice tone="danger"
      >{data.calculationError}</Notice
    >{/if}
  {#if data.calculated}
    <ol class="record-list">
      {#each data.calculated.ingredients as ingredient (ingredient.id)}
        <li>
          <strong>{ingredient.position}. {ingredient.product_name}</strong>
          <p class="technical">
            {ingredient.quantity === null
              ? `Top up to ${decimal(data.calculated.requested_quantity)} ${version.target_unit} final volume`
              : `${decimal(ingredient.quantity)} ${ingredient.unit}`}
          </p>
          {#if ingredient.instruction}<p>{ingredient.instruction}</p>{/if}
        </li>
      {/each}
    </ol>
    {#if !data.preparing}<div>
        <a
          class="ui-button"
          href={resolve(
            `/chemistry/versions/[id]?prepare=1&size=${encodeURIComponent(data.size)}`,
            { id: version.id },
          )}>Record actual preparation</a
        >
      </div>{/if}
  {/if}
</section>
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>{/if}
{#if data.preparing && data.calculated}
  <form method="POST" class="editor catalogue-panel" id="preparation">
    <SectionHeader
      title="Record actual preparation"
      description="Saving posts the ingredient withdrawals and the measured or reported yield in one transaction."
    />
    <input
      type="hidden"
      name="request_id"
      value={form?.values?.request_id ?? data.requestId}
    />
    <input
      type="hidden"
      name="requested_quantity"
      value={data.calculated.requested_quantity}
    />
    {#each data.calculated.ingredients as item (item.id)}
      {@const matches = data.stock.filter(
        (row) =>
          row.product_id === item.product_id && row.balance_unit === item.unit,
      )}
      <fieldset class="ops-fieldset">
        <legend>{item.position}. {item.product_name}</legend>
        <p class="muted">
          Planned {item.quantity === null
            ? 'top-up to the final target'
            : `${decimal(item.quantity)} ${item.unit}`}
        </p>
        <input type="hidden" name="ingredient" value={item.id} />
        <input type="hidden" name={`unit_${item.id}`} value={item.unit} />
        <div class="form-grid">
          <label
            >Actual source lot<select
              name={`lot_${item.id}`}
              required
              value={value(`lot_${item.id}`)}
            >
              <option value=""
                >{matches.length
                  ? 'Select the lot and location'
                  : 'No available stock in this unit'}</option
              >
              {#each matches as row (`${row.id}:${row.location_id}`)}
                <option value={`${row.id}:${row.location_id}`}
                  >{row.manufacturer_lot_code ?? row.id.slice(0, 8)} · {row.location_code}
                  · {decimal(row.available_quantity)}
                  {row.balance_unit}</option
                >
              {/each}
            </select></label
          >
          <label
            >Actual quantity ({item.unit})<input
              name={`actual_${item.id}`}
              type="number"
              min=".000001"
              step=".000001"
              required
              value={value(`actual_${item.id}`)}
            /></label
          >
        </div>
      </fieldset>
    {/each}
    <div class="form-grid">
      <label
        >Final quantity ({version.target_unit})<input
          name="final_quantity"
          type="number"
          min=".000001"
          step=".000001"
          required
          value={value('final_quantity')}
        /></label
      >
      <label
        >Final quantity basis<select
          name="final_basis"
          required
          value={value('final_basis')}
        >
          <option value="">Select measured or reported</option><option
            value="measured">Measured</option
          ><option value="reported">Reported</option>
        </select></label
      >
      <label
        >Destination container<select
          name="container_id"
          required
          value={value('container_id')}
        >
          <option value="">Select an unassigned container</option>
          {#each data.containers as item (item.id)}<option value={item.id}
              >{item.code} · {item.location_code}</option
            >{/each}
        </select></label
      >
      <label
        >Operator<input
          name="actor"
          value={value('actor')}
          placeholder="local-operator"
        /></label
      >
      <label
        >Prepared at (UTC)<input
          name="prepared_at"
          type="datetime-local"
          value={value('prepared_at')}
        /></label
      >
      <label
        >Measured temperature (°C)<input
          name="temperature_c"
          type="number"
          step=".01"
          value={value('temperature_c')}
        /></label
      >
      <label
        >Deviations<textarea name="deviations" value={value('deviations')}
        ></textarea></label
      >
      <label
        >Preparation notes<textarea name="notes" value={value('notes')}
        ></textarea></label
      >
    </div>
    {#if !data.containers.length}<p>
        <a
          href={resolve('/chemistry/[resource]/[id]', {
            resource: 'containers',
            id: 'new',
          })}>Register a container</a
        > to store the prepared solution.
      </p>{/if}
    <details
      open={Boolean(value('capacity_source') || value('expiration_source'))}
    >
      <summary>Documented storage and processing limits</summary>
      <div class="form-grid">
        <label
          >Expiration date<input
            type="date"
            name="expiration_date"
            value={value('expiration_date')}
          /></label
        >
        <label
          >Expiration guidance<input
            name="expiration_guidance"
            value={value('expiration_guidance')}
          /></label
        >
        <label
          >Expiration source<input
            name="expiration_source"
            value={value('expiration_source')}
          /></label
        >
        <label
          >Capacity basis<select name="capacity_basis" bind:value={basis}>
            <option value="unknown">Unknown</option><option value="manufacturer"
              >Manufacturer-defined</option
            ><option value="operator">Operator-defined</option>
          </select></label
        >
        {#if basis !== 'unknown'}
          <label
            >Capacity unit<select
              name="capacity_unit"
              required
              value={value('capacity_unit')}
            >
              <option value="">Select a unit</option>
              {#each Object.entries(unitLabels) as [key, label] (key)}<option
                  value={key}>{label}</option
                >{/each}
            </select></label
          >
          <label
            >Total limit for this batch<input
              name="capacity_limit"
              type="number"
              min=".000001"
              step=".000001"
              required
              value={value('capacity_limit')}
            /></label
          >
          <label
            >Film-equivalent or area definition<input
              name="capacity_definition"
              required
              value={value('capacity_definition')}
            /></label
          >
          <label
            >Capacity source<input
              name="capacity_source"
              required
              value={value('capacity_source')}
            /></label
          >
        {/if}
      </div>
    </details>
    <button type="submit">Confirm preparation and stock withdrawals</button>
  </form>
{/if}
