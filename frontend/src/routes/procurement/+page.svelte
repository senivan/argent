<script lang="ts">
  import { resolve } from '$app/paths';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import { orderStatus, paymentStatus } from '$lib/operations';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const columns = [
    { key: 'reference', label: 'Order reference' },
    { key: 'supplier', label: 'Supplier' },
    { key: 'date', label: 'Order date' },
    { key: 'status', label: 'Fulfilment' },
    { key: 'payment', label: 'Payment' },
  ];
  const filtered = $derived(
    Object.entries(data.filters).some(
      ([key, value]) => !['offset', 'limit'].includes(key) && value,
    ),
  );

  function pageQuery(offset: number) {
    return new URLSearchParams({
      ...data.filters,
      offset: String(offset),
    }).toString();
  }
</script>

<svelte:head><title>Purchase orders | Argent</title></svelte:head>

<PageHeader title="Purchase orders">
  {#snippet actions()}
    <a class="ui-button" href={resolve('/procurement/new')}
      >New purchase order</a
    >
  {/snippet}
</PageHeader>
<FilterBar>
  <label
    ><span>Search orders</span><input
      type="search"
      name="q"
      value={data.filters.q ?? ''}
      maxlength="200"
    /></label
  >
  <label
    ><span>Fulfilment</span><select
      name="status"
      value={data.filters.status ?? ''}
    >
      <option value="">All statuses</option>
      {#each Object.entries(orderStatus) as [value, label] (value)}
        <option {value}>{label}</option>
      {/each}
    </select></label
  >
  <label
    ><span>Supplier</span><select
      name="supplier_id"
      value={data.filters.supplier_id ?? ''}
    >
      <option value="">All suppliers</option>
      {#each data.suppliers as supplier (supplier.value)}
        <option value={supplier.value}>{supplier.label}</option>
      {/each}
    </select></label
  >
</FilterBar>

{#snippet reference(order: (typeof data.orders.items)[number])}
  <a class="technical" href={resolve('/procurement/[id]', { id: order.id })}
    >{order.reference}</a
  >
{/snippet}
{#snippet fulfilment(order: (typeof data.orders.items)[number])}
  <StatusMark
    label={orderStatus[order.status]}
    tone={order.status === 'received'
      ? 'success'
      : order.status === 'partially_received'
        ? 'warning'
        : order.status === 'cancelled'
          ? 'danger'
          : order.status === 'ordered'
            ? 'info'
            : 'neutral'}
  />
{/snippet}

{#if data.orders.items.length}
  <DataTable
    label="Purchase orders"
    rows={data.orders.items}
    {columns}
    rowKey={(row) => row.id}
  >
    {#snippet cell(row, key)}
      {#if key === 'reference'}{@render reference(row)}
      {:else if key === 'supplier'}{row.supplier_name}
      {:else if key === 'date'}<time class="technical" datetime={row.order_date}
          >{row.order_date}</time
        >
      {:else if key === 'status'}{@render fulfilment(row)}
      {:else}{paymentStatus[row.payment_status]}{/if}
    {/snippet}
    {#snippet record(row)}
      {@render reference(row)}
      <div class="record-meta">
        <span>{row.supplier_name}</span><time
          class="technical"
          datetime={row.order_date}>{row.order_date}</time
        >
      </div>
      <div class="record-meta">
        {@render fulfilment(row)}<span>{paymentStatus[row.payment_status]}</span
        >
      </div>
    {/snippet}
  </DataTable>
{:else}
  <StateView
    kind="empty"
    title={filtered || data.orders.offset > 0
      ? 'No matching results'
      : 'No purchase orders yet'}
    description={filtered
      ? 'Change the filters to broaden the results.'
      : undefined}
  />
{/if}
<Pagination
  total={data.orders.total}
  offset={data.orders.offset}
  limit={data.orders.limit}
>
  {#snippet previous()}
    <a
      href={resolve(
        `/procurement?${pageQuery(Math.max(0, data.orders.offset - data.orders.limit))}`,
      )}>Previous</a
    >
  {/snippet}
  {#snippet next()}
    <a
      href={resolve(
        `/procurement?${pageQuery(data.orders.offset + data.orders.limit)}`,
      )}>Next</a
    >
  {/snippet}
</Pagination>
