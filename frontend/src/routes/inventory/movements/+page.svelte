<script lang="ts">
  import { resolve } from '$app/paths';
  import { decimal, locationLabel, movementTypes } from '$lib/operations';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const pageQuery = (offset: number) =>
    new URLSearchParams({ ...data.filters, offset: String(offset) }).toString();
  const location = (id: string | null) => {
    const match = data.locations.find((place) => place.id === id);
    return match ? locationLabel(match) : '—';
  };
</script>

<svelte:head><title>Movement history | Argent</title></svelte:head>
<div class="catalogue-heading">
  <h1>Movement history</h1>
  {#if data.lot?.tracking_policy === 'quantity_based'}
    <a
      class="action secondary"
      href={resolve(`/inventory/move?lot_id=${data.lot.id}`)}
      >Record lot movement</a
    >
  {/if}
</div>
{#if data.lot}
  <p>
    {data.lot.product_name}{data.lot.manufacturer_lot_code
      ? ` · Lot ${data.lot.manufacturer_lot_code}`
      : ''}
    <a href={resolve('/inventory/movements')}>Show all lots</a>
  </p>
{/if}
<form method="GET" class="catalogue-panel filters">
  {#if data.lot}<input type="hidden" name="lot_id" value={data.lot.id} />{/if}
  <label
    ><span>Product</span><select
      name="product_id"
      value={data.filters.product_id ?? ''}
    >
      <option value="">All products</option>
      {#each data.products as product (product.id)}<option value={product.id}
          >{product.name}</option
        >{/each}
    </select></label
  >
  <label
    ><span>Location</span><select
      name="location_id"
      value={data.filters.location_id ?? ''}
    >
      <option value="">All locations</option>
      {#each data.locations as place (place.id)}<option value={place.id}
          >{locationLabel(place)}</option
        >{/each}
    </select></label
  >
  <button type="submit">Apply filters</button>
</form>
{#if form?.error}<p class="notice error-notice" role="alert">
    {form.error}
  </p>{/if}

{#if data.history.items.length}
  <ul class="record-list">
    {#each data.history.items as movement (movement.id)}
      <li id={`movement-${movement.id}`}>
        <div class="catalogue-heading">
          <strong
            >{movementTypes[movement.kind]} · {movement.product_name}</strong
          >
          <span>{decimal(movement.quantity)} {movement.unit}</span>
        </div>
        <div class="record-meta">
          {#if movement.source_id}<span
              >From {location(movement.source_id)}</span
            >{/if}
          {#if movement.destination_id}<span
              >To {location(movement.destination_id)}</span
            >{/if}
          <span>{movement.occurred_at}</span><span>{movement.actor}</span>
        </div>
        <p>{movement.reason}{movement.notes ? ` · ${movement.notes}` : ''}</p>
        <div class="inline-actions">
          {#if movement.operation_type === 'goods_receipt'}
            <a
              href={resolve('/procurement/receipts/[id]', {
                id: movement.operation_id,
              })}>Originating receipt</a
            >
          {/if}
          {#if !data.lot}<a
              href={resolve(`/inventory/movements?lot_id=${movement.lot_id}`)}
              >Lot history</a
            >{/if}
          {#if movement.reverses_id}<small
              >Reverses {movement.reverses_id}</small
            >{/if}
          {#if movement.reversed_by_id}<small
              >Reversed by {movement.reversed_by_id}</small
            >{/if}
        </div>
        {#if movement.kind !== 'reversal' && !movement.reversed_by_id}
          <details open={form?.values?.movement_id === movement.id}>
            <summary>Reverse movement</summary>
            <form method="POST" class="filters">
              <input type="hidden" name="movement_id" value={movement.id} />
              <input
                type="hidden"
                name="request_id"
                value={form?.values?.movement_id === movement.id
                  ? form.values.request_id
                  : data.requestId}
              />
              <label
                ><span>Reversal reason</span><input
                  name="reason"
                  value={form?.values?.movement_id === movement.id
                    ? form.values.reason
                    : ''}
                  required
                /></label
              >
              <label
                ><span>Operator</span><input
                  name="actor"
                  placeholder="local-operator"
                /></label
              >
              <button type="submit" class="secondary">Record reversal</button>
            </form>
          </details>
        {/if}
      </li>
    {/each}
  </ul>
{:else}<p class="catalogue-panel">No movements match.</p>{/if}
<nav class="pagination" aria-label="Movement pages">
  {#if data.history.offset > 0}<a
      href={resolve(
        `/inventory/movements?${pageQuery(Math.max(0, data.history.offset - data.history.limit))}`,
      )}>Previous</a
    >{/if}
  <span>{data.history.total} movements</span>
  {#if data.history.offset + data.history.limit < data.history.total}<a
      href={resolve(
        `/inventory/movements?${pageQuery(data.history.offset + data.history.limit)}`,
      )}>Next</a
    >{/if}
</nav>
