<script lang="ts">
  import { resolve } from '$app/paths';
  import { decimal, locationLabel } from '$lib/operations';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const columns = [
    { key: 'product', label: 'Product / lot' },
    { key: 'location', label: 'Location' },
    { key: 'existing', label: 'Quantity at location', numeric: true },
    { key: 'available', label: 'Available quantity', numeric: true },
    { key: 'cost', label: 'Acquisition cost', numeric: true },
  ];
  const filtered = $derived(
    Object.entries(data.filters).some(
      ([key, value]) => !['offset', 'limit'].includes(key) && value,
    ),
  );
  const pageQuery = (offset: number) =>
    new URLSearchParams({ ...data.filters, offset: String(offset) }).toString();
</script>

<svelte:head><title>Stock | Argent</title></svelte:head>
<PageHeader title="Stock">
  {#snippet actions()}
    <a
      class="ui-button"
      data-variant="secondary"
      href={resolve('/catalogue/scan?target=stock')}>Scan product</a
    >
    <a class="ui-button" href={resolve('/inventory/register')}
      >Register existing stock</a
    >
  {/snippet}
</PageHeader>
<FilterBar>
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
      {#each data.locations as location (location.id)}<option
          value={location.id}>{locationLabel(location)}</option
        >{/each}
    </select></label
  >
</FilterBar>

{#snippet stockIdentity(row: (typeof data.balances.items)[number])}
  <strong>{row.product_name}</strong>
  {#if row.manufacturer_lot_code}<div class="muted technical">
      Lot {row.manufacturer_lot_code}
    </div>{/if}
  <div class="record-meta">
    <span>Acquired {row.acquired_on}</span>{#if row.expiration_date}<span
        >Expires {row.expiration_date}</span
      >{/if}
  </div>
  <div class="inline-actions">
    <a href={resolve(`/inventory/movements?lot_id=${row.id}`)}>Lot history</a>
    {#if row.tracking_policy === 'individual' && row.roll_film && !row.pending_individual}
      <a href={resolve(`/film?lot_id=${row.id}`)}>View physical rolls</a>
    {:else if row.pending_individual && row.roll_film}
      <a href={resolve(`/film?lot_id=${row.id}`)}>Review film lot</a>
    {:else if row.pending_individual}
      <a
        href={resolve(
          `/film/lab/[section]?lot_id=${row.id}&product_id=${row.product_id}`,
          { section: 'equipment' },
        )}>Register equipment</a
      >
    {/if}
    {#if row.prepared_solution}
      <a href={resolve('/chemistry/solutions/[id]', { id: row.id })}
        >Prepared solution</a
      >
    {:else if row.tracking_policy === 'quantity_based'}
      <a
        href={resolve(
          `/inventory/move?lot_id=${row.id}&source_id=${row.location_id}`,
        )}>Transfer or adjust</a
      >
    {/if}
  </div>
{/snippet}
{#snippet stockCost(row: (typeof data.balances.items)[number])}
  {row.unit_cost === null
    ? 'Unknown'
    : `${row.currency} ${decimal(row.unit_cost)} per ${row.unit}`}
{/snippet}

{#if data.balances.items.length}
  <DataTable
    label="Stock"
    rows={data.balances.items}
    {columns}
    rowKey={(row) => `${row.id}:${row.location_id}`}
  >
    {#snippet cell(row, key)}
      {#if key === 'product'}{@render stockIdentity(row)}
      {:else if key === 'location'}<span class="technical"
          >{row.location_code}</span
        ><br />{row.location_name}
      {:else if key === 'existing'}{decimal(row.quantity)} {row.balance_unit}
      {:else if key === 'available'}
        {decimal(row.available_quantity)}
        {row.balance_unit}
        {#if row.pending_individual}<div class="muted">
            Pending instance registration
          </div>{/if}
      {:else}{@render stockCost(row)}{/if}
    {/snippet}
    {#snippet record(row)}
      {@render stockIdentity(row)}
      <div class="record-meta">
        <span>{row.location_code} · {row.location_name}</span>
      </div>
      <div class="record-meta">
        {#if row.pending_individual}<span
            >{decimal(row.quantity)}
            {row.unit} pending instance registration</span
          >
        {:else}<span
            >{decimal(row.available_quantity)}
            {row.balance_unit} available</span
          >{/if}
        <span>Acquisition cost {@render stockCost(row)}</span>
      </div>
    {/snippet}
  </DataTable>
{:else}
  <StateView
    kind="empty"
    title={filtered || data.balances.offset > 0
      ? 'No matching results'
      : 'No stock balances yet'}
    description={filtered
      ? 'Change the filters to broaden the results.'
      : undefined}
  />
{/if}
<Pagination
  total={data.balances.total}
  offset={data.balances.offset}
  limit={data.balances.limit}
>
  {#snippet previous()}
    <a
      href={resolve(
        `/inventory?${pageQuery(Math.max(0, data.balances.offset - data.balances.limit))}`,
      )}>Previous</a
    >
  {/snippet}
  {#snippet next()}
    <a
      href={resolve(
        `/inventory?${pageQuery(data.balances.offset + data.balances.limit)}`,
      )}>Next</a
    >
  {/snippet}
</Pagination>
