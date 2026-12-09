<script lang="ts">
  import { resolve } from '$app/paths';
  import { decimal } from '$lib/operations';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';
  let { data }: PageProps = $props();
  const columns = [
    { key: 'name', label: 'Prepared solution' },
    { key: 'container', label: 'Container / location' },
    { key: 'state', label: 'State' },
    { key: 'quantity', label: 'Remaining amount', numeric: true },
  ];
  const query = (offset: number) =>
    new URLSearchParams({
      active_only: String(data.active),
      offset: String(offset),
    });
</script>

<svelte:head><title>Prepared solutions | Argent</title></svelte:head>
<PageHeader
  title="Prepared solutions"
  description="Physical quantities are taken from the inventory ledger."
>
  {#snippet actions()}<a
      class="ui-button"
      href={resolve('/chemistry/formulations')}>Choose a formulation</a
    >{/snippet}
</PageHeader>
<FilterBar>
  <label
    >Show<select name="active_only" value={String(data.active)}>
      <option value="false">All preparations, including depleted</option><option
        value="true">Current contents only</option
      >
    </select></label
  >
</FilterBar>
{#if data.records.items.length}
  <DataTable
    label="Prepared solutions"
    rows={data.records.items}
    {columns}
    rowKey={(row) => row.lot_id}
  >
    {#snippet cell(row, key)}
      {#if key === 'name'}<a
          href={resolve('/chemistry/solutions/[id]', { id: row.lot_id })}
          >{row.formulation_name}</a
        >
        <div class="technical muted">
          {row.lot_id.slice(0, 8)} · {row.purpose}
        </div>
      {:else if key === 'container'}{row.container_code ?? 'Unassigned'}
        {row.location_code ?? ''}
      {:else if key === 'state'}{row.available
          ? 'Available'
          : Number(row.remaining_quantity) > 0
            ? 'On hold'
            : 'Depleted'}
      {:else}{decimal(row.remaining_quantity)} {row.unit}{/if}
    {/snippet}
    {#snippet record(row)}
      <a href={resolve('/chemistry/solutions/[id]', { id: row.lot_id })}
        >{row.formulation_name}</a
      >
      <div class="record-meta">
        <span class="technical">{row.lot_id.slice(0, 8)}</span><span
          >{row.purpose}</span
        ><span>{row.container_code ?? 'Unassigned'}</span>
      </div>
      <div class="technical">{decimal(row.remaining_quantity)} {row.unit}</div>
    {/snippet}
  </DataTable>
{:else}<StateView kind="empty" title="No matching prepared solutions" />{/if}
<Pagination
  total={data.records.total}
  offset={data.records.offset}
  limit={data.records.limit}
>
  {#snippet previous()}<a
      href={resolve(
        `/chemistry/solutions?${query(Math.max(0, data.records.offset - data.records.limit))}`,
      )}>Previous</a
    >{/snippet}
  {#snippet next()}<a
      href={resolve(
        `/chemistry/solutions?${query(data.records.offset + data.records.limit)}`,
      )}>Next</a
    >{/snippet}
</Pagination>
