<script lang="ts">
  import { resolve } from '$app/paths';
  import { words } from '$lib/chemistry/types';
  import { locationLabel } from '$lib/operations';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const headings = {
    products: [
      'Chemical catalogue',
      'Physical form',
      'Processing role',
      'Package contents',
    ],
    substances: [
      'Chemical substances',
      'Formula',
      'Documented identifiers',
      'Hydrate form',
    ],
    stock: [
      'Chemical stock',
      'Manufacturer batch',
      'Storage location',
      'Available quantity',
    ],
    containers: [
      'Chemistry storage',
      'Location',
      'Assigned lot',
      'Contents remaining',
    ],
  };
  const heading = $derived(headings[data.view]);
  const columns = $derived([
    { key: 'title', label: 'Record' },
    { key: 'first', label: heading[1] },
    { key: 'second', label: heading[2] },
    {
      key: 'third',
      label: heading[3],
      numeric: data.view === 'stock' || data.view === 'containers',
    },
  ]);
  const resource = $derived(data.view === 'stock' ? 'lots' : data.view);

  function pageQuery(offset: number) {
    return new URLSearchParams({
      ...data.filters,
      view: data.view,
      offset: String(offset),
    });
  }
</script>

<svelte:head><title>{heading[0]} | Argent</title></svelte:head>
<PageHeader
  title={heading[0]}
  description={data.view === 'stock'
    ? 'Quantities are calculated from inventory movements.'
    : undefined}
>
  {#snippet actions()}
    {#if data.view === 'substances'}
      <a
        class="ui-button"
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'substances',
          id: 'new',
        })}>New substance</a
      >
    {:else if data.view === 'containers'}
      <a
        class="ui-button"
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'containers',
          id: 'new',
        })}>Register container</a
      >
    {:else if data.view === 'products'}
      <a
        class="ui-button"
        href={resolve('/chemistry/[resource]/[id]?edit=1', {
          resource: 'products',
          id: 'new',
        })}>Specify a catalogue product</a
      >
      <a
        class="ui-button"
        data-variant="secondary"
        href={resolve('/catalogue/scan?target=chemistry')}>Scan a product</a
      >
    {:else}
      <a
        class="ui-button"
        href={resolve('/catalogue/scan?target=chemistry-stock')}
        >Scan stock product</a
      >
      <a
        class="ui-button"
        data-variant="secondary"
        href={resolve('/inventory/register')}>Register owned stock</a
      >
    {/if}
  {/snippet}
</PageHeader>

<FilterBar>
  <input type="hidden" name="view" value={data.view} />
  {#if data.filters.product_id}<input
      type="hidden"
      name="product_id"
      value={data.filters.product_id}
    />{/if}
  {#if data.view === 'products' || data.view === 'substances'}
    <label
      >Search<input
        type="search"
        name="q"
        maxlength="200"
        value={data.filters.q ?? ''}
      /></label
    >
  {:else}
    <label
      >Storage location<select
        name="location_id"
        value={data.filters.location_id ?? ''}
      >
        <option value="">All locations</option>
        {#each data.locations as item (item.id)}<option value={item.id}
            >{locationLabel(item)}</option
          >{/each}
      </select></label
    >
  {/if}
</FilterBar>

{#if data.filters.product_id}<div>
    <a href={resolve('/chemistry?view=stock')}>Show all chemical stock</a>
  </div>{/if}
{#if data.rows.length}
  <DataTable
    label={heading[0]}
    rows={data.rows}
    {columns}
    rowKey={(row) => row.key}
  >
    {#snippet cell(row, field)}
      {#if field === 'title'}<a
          href={resolve('/chemistry/[resource]/[id]', { resource, id: row.id })}
          >{row.title}</a
        >
      {:else if field === 'first'}{data.view === 'products'
          ? words(row.first)
          : row.first}
      {:else if field === 'second'}{data.view === 'products'
          ? words(row.second)
          : row.second}
      {:else}{row.third}{/if}
    {/snippet}
    {#snippet record(row)}
      <a href={resolve('/chemistry/[resource]/[id]', { resource, id: row.id })}
        >{row.title}</a
      >
      <div class="record-meta">
        <span>{data.view === 'products' ? words(row.first) : row.first}</span
        ><span>{data.view === 'products' ? words(row.second) : row.second}</span
        >
      </div>
      <p class="technical">{row.third}</p>
    {/snippet}
  </DataTable>
{:else}<StateView kind="empty" title="No matching chemistry records" />{/if}
<Pagination total={data.total} offset={data.offset} limit={data.limit}>
  {#snippet previous()}<a
      href={resolve(
        `/chemistry?${pageQuery(Math.max(0, data.offset - data.limit))}`,
      )}>Previous</a
    >{/snippet}
  {#snippet next()}<a
      href={resolve(`/chemistry?${pageQuery(data.offset + data.limit)}`)}
      >Next</a
    >{/snippet}
</Pagination>
