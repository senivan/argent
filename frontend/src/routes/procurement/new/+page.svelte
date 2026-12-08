<script lang="ts">
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  let extraRows = $state<string[]>([]);
  let removedRows = $state<string[]>([]);
  let entered = $state<Record<string, string>>({});
  const rows = $derived(
    [...(form?.positions ?? ['0']), ...extraRows].filter(
      (key) => !removedRows.includes(key),
    ),
  );
  const value = (name: string, fallback = '') =>
    entered[name] ?? form?.values?.[name] ?? fallback;

  function rememberValue(event: Event) {
    const input = event.target;
    if (
      input instanceof HTMLInputElement ||
      input instanceof HTMLSelectElement ||
      input instanceof HTMLTextAreaElement
    ) {
      entered[input.name] = input.value;
    }
  }
</script>

<svelte:head><title>New purchase order | Argent</title></svelte:head>
<h1>New purchase order</h1>
{#if form?.error}<p class="notice error-notice" role="alert">
    {form.error}
  </p>{/if}
<form
  method="POST"
  class="catalogue-panel editor"
  oninput={rememberValue}
  onchange={rememberValue}
>
  <div class="form-grid">
    <label
      ><span>Supplier</span><select
        name="supplier_id"
        value={value('supplier_id')}
        required
      >
        <option value="">Select a supplier</option>
        {#each data.suppliers as supplier (supplier.value)}
          <option value={supplier.value}>{supplier.label}</option>
        {/each}
      </select></label
    >
    <label
      ><span>Order reference (optional)</span><input
        name="reference"
        value={value('reference')}
        maxlength="120"
      /></label
    >
    <label
      ><span>Supplier order reference</span><input
        name="external_reference"
        value={value('external_reference')}
      /></label
    >
    <label
      ><span>Order date</span><input
        type="date"
        name="order_date"
        value={value('order_date', data.today)}
        required
      /></label
    >
    <label
      ><span>Expected delivery</span><input
        type="date"
        name="expected_delivery_date"
        value={value('expected_delivery_date')}
      /></label
    >
    <label
      ><span>Currency code</span><input
        name="currency"
        value={value('currency')}
        maxlength="3"
        required
      /></label
    >
    <label
      ><span>Shipping cost</span><input
        type="number"
        min="0"
        step="0.0001"
        name="shipping_cost"
        value={value('shipping_cost')}
      /></label
    >
    <label
      ><span>Order discount</span><input
        type="number"
        min="0"
        step="0.0001"
        name="discount"
        value={value('discount')}
      /></label
    >
    <label
      ><span>Other charges</span><input
        type="number"
        min="0"
        step="0.0001"
        name="other_charges"
        value={value('other_charges')}
      /></label
    >
  </div>
  <label
    ><span>Notes</span><textarea name="notes" value={value('notes')} rows="2"
    ></textarea></label
  >
  <h2>Order items</h2>
  {#each rows as position, index (position)}
    <fieldset class="ops-fieldset">
      <legend>Item {index + 1}</legend>
      <input type="hidden" name="position" value={position} />
      <div class="form-grid">
        <label
          ><span>Product</span><select
            name={`product-${position}`}
            value={value(`product-${position}`)}
            required
          >
            <option value="">Select a product</option>
            {#each data.products as product (product.id)}
              <option value={product.id}>{product.name} ({product.unit})</option
              >
            {/each}
          </select></label
        >
        <label
          ><span>Ordered quantity</span><input
            type="number"
            min="0.000001"
            step="0.000001"
            name={`quantity-${position}`}
            value={value(`quantity-${position}`)}
            required
          /></label
        >
        <label
          ><span>Agreed unit price</span><input
            type="number"
            min="0"
            step="0.0001"
            name={`price-${position}`}
            value={value(`price-${position}`)}
            required
          /></label
        >
        <label
          ><span>Discount per unit</span><input
            type="number"
            min="0"
            step="0.0001"
            name={`discount-${position}`}
            value={value(`discount-${position}`)}
          /></label
        >
        <label
          ><span>Item notes</span><input
            name={`notes-${position}`}
            value={value(`notes-${position}`)}
          /></label
        >
      </div>
      {#if rows.length > 1}
        <button
          class="secondary"
          type="button"
          onclick={() => (removedRows = [...removedRows, position])}
          >Remove item</button
        >
      {/if}
    </fieldset>
  {/each}
  <div class="inline-actions">
    <button
      type="button"
      class="secondary"
      disabled={rows.length >= 100}
      onclick={() => (extraRows = [...extraRows, crypto.randomUUID()])}
      >Add item</button
    >
    <button type="submit">Save draft</button>
  </div>
</form>
