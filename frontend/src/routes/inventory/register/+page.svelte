<script lang="ts">
  import { locationLabel } from '$lib/operations';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const value = (name: string, fallback = '') =>
    form?.values?.[name] ?? fallback;
  let productId = $derived(value('product_id'));
  const product = $derived(data.products.find((item) => item.id === productId));
</script>

<svelte:head><title>Register existing stock | Argent</title></svelte:head>
<h1>Register existing stock</h1>
{#if form?.error}<p class="notice error-notice" role="alert">
    {form.error}
  </p>{/if}
<form method="POST" class="catalogue-panel editor">
  <input
    type="hidden"
    name="request_id"
    value={value('request_id', data.requestId)}
  />
  <div class="form-grid">
    <label
      ><span>Product</span><select
        name="product_id"
        bind:value={productId}
        required
      >
        <option value="">Select product</option>
        {#each data.products as item (item.id)}<option value={item.id}
            >{item.name} ({item.unit})</option
          >{/each}
      </select></label
    >
    <label
      ><span>Quantity</span><input
        name="quantity"
        type="number"
        min={product?.tracking_policy === 'individual' ? '1' : '0.000001'}
        step={product?.tracking_policy === 'individual' ? '1' : '0.000001'}
        value={value('quantity')}
        required
      /></label
    >
    <label
      ><span>Unit</span><input
        name="unit"
        value={product?.unit ?? value('unit')}
        required
      /></label
    >
    <label
      ><span>Destination</span><select
        name="destination_id"
        value={value('destination_id')}
        required
      >
        <option value="">Select storage</option>
        {#each data.locations as place (place.id)}<option value={place.id}
            >{locationLabel(place)}</option
          >{/each}
      </select></label
    >
    <label
      ><span>Acquisition date</span><input
        name="acquired_on"
        type="date"
        value={value('acquired_on', data.today)}
        required
      /></label
    >
    <label
      ><span>Manufacturer lot code</span><input
        name="manufacturer_lot_code"
        value={value('manufacturer_lot_code')}
      /></label
    >
    <label
      ><span>Expiration date</span><input
        name="expiration_date"
        type="date"
        value={value('expiration_date')}
      /></label
    >
    <label
      ><span>Acquisition cost per unit</span><input
        name="unit_cost"
        type="number"
        min="0"
        step="0.0001"
        value={value('unit_cost')}
      /></label
    >
    <label
      ><span>Currency code</span><input
        name="currency"
        value={value('currency')}
        maxlength="3"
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
  <label
    ><span>Notes</span><textarea name="notes" value={value('notes')} rows="2"
    ></textarea></label
  >
  <button type="submit">Register stock</button>
</form>
