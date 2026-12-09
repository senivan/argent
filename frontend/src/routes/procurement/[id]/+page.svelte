<script lang="ts">
  import { resolve } from '$app/paths';
  import {
    decimal,
    locationLabel,
    orderStatus,
    paymentStatus,
  } from '$lib/operations';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const order = $derived(data.order);
  const open = $derived(
    ['ordered', 'partially_received'].includes(order.status),
  );
  const outstanding = $derived(
    order.items.filter((item) => Number(item.outstanding_quantity) > 0),
  );
  const receivable = $derived(
    data.scanned
      ? outstanding.filter((item) => item.product_id === data.scanned)
      : outstanding,
  );
  const activeLocations = $derived(
    data.locations.filter((location) => location.active),
  );
  const value = (name: string, fallback = '') =>
    form?.values?.[name] ?? fallback;
  const location = (id: string | null) => {
    const match = data.locations.find((item) => item.id === id);
    return match ? locationLabel(match) : '—';
  };
</script>

<svelte:head><title>{order.reference} | Argent</title></svelte:head>
<PageHeader title={order.reference} description={order.supplier_name} />
<div class="record-meta">
  <time class="technical" datetime={order.order_date}>{order.order_date}</time>
  <span>{orderStatus[order.status]}</span><span
    >{paymentStatus[order.payment_status]}</span
  >
  {#if order.expected_delivery_date}<span
      >Expected {order.expected_delivery_date}</span
    >{/if}
  {#if order.external_reference}<span
      >Supplier reference {order.external_reference}</span
    >{/if}
</div>
{#if form?.error}<p class="notice error-notice" role="alert">
    {form.error}
  </p>{/if}
<section class="catalogue-panel editor">
  <div class="catalogue-heading">
    <h2>Order items</h2>
    <strong>{order.currency} {decimal(order.order_total)}</strong>
  </div>
  <div class="ops-table">
    <table>
      <thead
        ><tr
          ><th>Product</th><th class="numeric">Ordered</th><th class="numeric"
            >Received</th
          ><th class="numeric">Accepted</th><th class="numeric">Rejected</th><th
            class="numeric">Cancelled</th
          ><th class="numeric">Outstanding</th><th class="numeric"
            >Unit price</th
          ></tr
        ></thead
      >
      <tbody>
        {#each order.items as item (item.id)}
          <tr>
            <th scope="row"
              >{item.product_name}<br /><small>{item.unit}</small></th
            >
            <td class="numeric">{decimal(item.ordered_quantity)}</td><td
              class="numeric">{decimal(item.received_quantity)}</td
            >
            <td class="numeric">{decimal(item.accepted_quantity)}</td><td
              class="numeric">{decimal(item.rejected_quantity)}</td
            >
            <td class="numeric">{decimal(item.cancelled_quantity)}</td><td
              class="numeric">{decimal(item.outstanding_quantity)}</td
            >
            <td class="numeric"
              >{decimal(item.unit_price)}{#if Number(item.unit_discount)}<br
                /><small>−{decimal(item.unit_discount)} discount</small
                >{/if}</td
            >
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
  <div class="record-meta">
    <span>Goods {decimal(order.goods_total)}</span><span
      >Shipping {decimal(order.shipping_cost)}</span
    >
    <span>Order discount {decimal(order.discount)}</span><span
      >Other charges {decimal(order.other_charges)}</span
    >
  </div>
  {#if order.notes}<p>{order.notes}</p>{/if}
  <div class="inline-actions">
    {#if open || order.status === 'draft'}
      {#if order.status === 'draft'}
        <form method="POST" action="?/transition">
          <button name="transition" value="place">Place order</button>
        </form>
      {/if}
      <details>
        <summary
          >{order.status === 'draft'
            ? 'Cancel draft'
            : 'Cancel outstanding items'}</summary
        >
        <form method="POST" action="?/transition" class="editor">
          <p>
            {order.status === 'draft'
              ? 'Cancel this purchase order draft?'
              : 'Cancel all outstanding quantities on this order?'}
          </p>
          <button data-variant="destructive" name="transition" value="cancel"
            >Confirm cancellation</button
          >
        </form>
      </details>
    {/if}
    <form method="POST" action="?/payment" class="inline-actions">
      <label
        ><span>Payment status</span><select
          name="payment_status"
          value={order.payment_status}
        >
          {#each Object.entries(paymentStatus) as [key, label] (key)}<option
              value={key}>{label}</option
            >{/each}
        </select></label
      >
      <button class="secondary" type="submit">Update payment</button>
    </form>
  </div>
  {#if open && outstanding.length}
    <details>
      <summary>Cancel part of a line</summary>
      <form method="POST" action="?/cancellation" class="filters">
        <label
          ><span>Order item</span><select name="order_item_id" required>
            {#each outstanding as item (item.id)}<option value={item.id}
                >{item.product_name} ({decimal(item.cancelled_quantity)} already cancelled)</option
              >{/each}
          </select></label
        >
        <label
          ><span>Total quantity to cancel</span><input
            name="cancelled_quantity"
            type="number"
            min="0"
            step="0.000001"
            required
          /></label
        >
        <button type="submit" class="secondary">Save cancellation</button>
      </form>
    </details>
  {/if}
</section>

{#if open}
  <section class="catalogue-panel editor" id="receive">
    <div class="catalogue-heading">
      <h2>Receive delivery</h2>
      <a href={resolve(`/catalogue/scan?order=${order.id}`)}>Scan a product</a>
    </div>
    {#if data.scanned}
      <p class="notice">
        {receivable.length
          ? 'Barcode matched an outstanding order item.'
          : 'The scanned product has no outstanding items on this order.'}
        <a href={resolve('/procurement/[id]#receive', { id: order.id })}
          >Show all items</a
        >
      </p>
    {/if}
    {#if !activeLocations.length}
      <p>
        Tracked goods require an active <a
          href={resolve('/inventory/locations')}>storage location</a
        >.
      </p>
    {/if}
    {#if receivable.length}
      <form
        method="POST"
        action={data.scanned
          ? `?/receive&scanned=${data.scanned}`
          : '?/receive'}
        class="editor"
      >
        <input
          type="hidden"
          name="request_id"
          value={value('request_id', data.requestId)}
        />
        {#each receivable as item (item.id)}
          <fieldset class="ops-fieldset">
            <legend
              >{item.product_name} · {decimal(item.outstanding_quantity)}
              {item.unit} outstanding</legend
            >
            <input type="hidden" name="item" value={item.id} />
            <input
              type="hidden"
              name={`order-item-${item.id}`}
              value={item.id}
            />
            <input type="hidden" name={`unit-${item.id}`} value={item.unit} />
            <div class="form-grid">
              <label
                ><span>Received ({item.unit})</span><input
                  type="number"
                  min={item.tracking_policy === 'individual' ? '1' : '0.000001'}
                  max={item.outstanding_quantity}
                  step={item.tracking_policy === 'individual'
                    ? '1'
                    : '0.000001'}
                  name={`received-${item.id}`}
                  value={value(`received-${item.id}`)}
                /></label
              >
              <label
                ><span>Accepted</span><input
                  type="number"
                  min="0"
                  step="0.000001"
                  name={`accepted-${item.id}`}
                  value={value(`accepted-${item.id}`)}
                  placeholder="All received"
                /></label
              >
              <label
                ><span>Rejected</span><input
                  type="number"
                  min="0"
                  step="0.000001"
                  name={`rejected-${item.id}`}
                  value={value(`rejected-${item.id}`)}
                  placeholder="0"
                /></label
              >
              <label
                ><span>Destination</span><select
                  name={`destination-${item.id}`}
                  value={value(`destination-${item.id}`)}
                >
                  <option value="">Select storage</option>
                  {#each activeLocations as place (place.id)}<option
                      value={place.id}>{locationLabel(place)}</option
                    >{/each}
                </select></label
              >
              <label
                ><span>Manufacturer lot code</span><input
                  name={`lot-${item.id}`}
                  value={value(`lot-${item.id}`)}
                /></label
              >
              <label
                ><span>Expiration date</span><input
                  type="date"
                  name={`expires-${item.id}`}
                  value={value(`expires-${item.id}`)}
                /></label
              >
            </div>
          </fieldset>
        {/each}
        <div class="form-grid">
          <label
            ><span>Received at</span><input
              name="received_at"
              value={value('received_at')}
              placeholder="Now, or ISO 8601 with timezone"
            /></label
          >
          <label
            ><span>Operator</span><input
              name="actor"
              value={value('actor')}
              placeholder="local-operator"
            /></label
          >
          <label
            ><span>Receipt notes</span><textarea
              name="notes"
              value={value('notes')}
              rows="2"
            ></textarea></label
          >
        </div>
        <button type="submit">Record receipt</button>
      </form>
    {/if}
  </section>
{/if}

<section class="catalogue-panel editor" id="receipts">
  <h2>Receipts</h2>
  {#each order.receipts as receipt (receipt.id)}
    <details id={`receipt-${receipt.id}`} open>
      <summary>{receipt.received_at} · {receipt.actor}</summary>
      {#if receipt.notes}<p>{receipt.notes}</p>{/if}
      <ul class="record-list">
        {#each receipt.items as item (item.id)}
          <li>
            <strong
              >{order.items.find((line) => line.id === item.order_item_id)
                ?.product_name}</strong
            >
            <div class="record-meta">
              <span>Received {decimal(item.received_quantity)}</span><span
                >Accepted {decimal(item.accepted_quantity)}</span
              >
              <span>Rejected {decimal(item.rejected_quantity)}</span><span
                >{location(item.destination_id)}</span
              >
              {#if item.manufacturer_lot_code}<span
                  >Lot {item.manufacturer_lot_code}</span
                >{/if}
              {#if item.expiration_date}<span
                  >Expires {item.expiration_date}</span
                >{/if}
            </div>
            {#if item.lot_id}
              {#if item.chemical_stock}
                <a
                  class="ui-button"
                  data-variant="secondary"
                  href={resolve('/chemistry/[resource]/[id]', {
                    resource: 'lots',
                    id: item.lot_id,
                  })}>Open chemical lot</a
                >
              {:else if item.film_roll_count}
                <a
                  class="ui-button"
                  data-variant="secondary"
                  href={resolve(`/film?lot_id=${item.lot_id}`)}
                  >Place {item.film_roll_count} physical rolls</a
                >
              {:else if order.items.find((line) => line.id === item.order_item_id)?.tracking_policy === 'individual'}
                {@const line = order.items.find(
                  (entry) => entry.id === item.order_item_id,
                )}
                {#if line}<a
                    href={resolve(
                      `/film/lab/[section]?lot_id=${item.lot_id}&product_id=${line.product_id}`,
                      { section: 'equipment' },
                    )}>Register equipment from this lot</a
                  >{/if}
              {/if}
              <a href={resolve(`/inventory/movements?lot_id=${item.lot_id}`)}
                >View lot movements</a
              >
            {/if}
          </li>
        {/each}
      </ul>
    </details>
  {:else}
    <p>No deliveries recorded.</p>
  {/each}
</section>
