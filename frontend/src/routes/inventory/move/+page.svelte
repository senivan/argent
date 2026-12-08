<script lang="ts">
  import { locationLabel } from '$lib/operations';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const value = (name: string, fallback = '') =>
    form?.values?.[name] ?? fallback;
  let kind = $derived(value('kind', 'transfer'));
  const requiresSource = $derived(
    ['transfer', 'consumption', 'disposal'].includes(kind),
  );
  const allowsDestination = $derived(
    kind === 'transfer' || kind === 'adjustment',
  );
</script>

<svelte:head><title>Stock movement | Argent</title></svelte:head>
<h1>Stock movement</h1>
<p>
  {data.lot.product_name}{data.lot.manufacturer_lot_code
    ? ` · Lot ${data.lot.manufacturer_lot_code}`
    : ''}
</p>
{#if form?.error}<p class="notice error-notice" role="alert">
    {form.error}
  </p>{/if}
<form method="POST" class="catalogue-panel editor">
  <input
    type="hidden"
    name="request_id"
    value={value('request_id', data.requestId)}
  />
  <input type="hidden" name="lot_id" value={data.lot.id} />
  <input type="hidden" name="unit" value={data.lot.unit} />
  <div class="form-grid">
    <label
      ><span>Movement type</span><select name="kind" bind:value={kind}>
        <option value="transfer">Transfer</option><option value="adjustment"
          >Adjustment</option
        >
        <option value="consumption">Consumption</option><option value="disposal"
          >Disposal</option
        >
      </select></label
    >
    <label
      ><span>Quantity ({data.lot.unit})</span><input
        name="quantity"
        type="number"
        min="0.000001"
        step="0.000001"
        value={value('quantity')}
        required
      /></label
    >
    <label
      ><span>Source</span><select
        name="source_id"
        value={value('source_id', data.source ?? '')}
        required={requiresSource}
      >
        <option value="">No source</option>
        {#each data.locations as place (place.id)}<option value={place.id}
            >{locationLabel(place)}</option
          >{/each}
      </select></label
    >
    {#if allowsDestination}
      <label
        ><span>Destination</span><select
          name="destination_id"
          value={value('destination_id')}
          required={kind === 'transfer'}
        >
          <option value="">No destination</option>
          {#each data.locations.filter((place) => place.active) as place (place.id)}<option
              value={place.id}>{locationLabel(place)}</option
            >{/each}
        </select></label
      >
    {/if}
    <label
      ><span>Reason</span><input
        name="reason"
        value={value('reason')}
        required
      /></label
    >
    <label
      ><span>Operator</span><input
        name="actor"
        value={value('actor')}
        placeholder="local-operator"
      /></label
    >
  </div>
  {#if kind === 'adjustment'}<p>
      Give a destination for an addition or a source for a removal.
    </p>{/if}
  <label
    ><span>Notes</span><textarea name="notes" value={value('notes')} rows="2"
    ></textarea></label
  >
  <button type="submit">Record movement</button>
</form>
