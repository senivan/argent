<script lang="ts">
  import { resolve } from '$app/paths';
  import CatalogueField from '$lib/CatalogueField.svelte';
  import { fieldText, recordTitle, resources } from '$lib/catalogue';
  import type { Field } from '$lib/catalogue';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
  const config = $derived(resources[data.resource]);
  const detailFields = $derived(
    config.summary
      .map((key) =>
        (config.fields as Field[]).find((field) => field.name === key),
      )
      .filter((field) => field !== undefined),
  );

  const columns = $derived([
    { key: '', label: config.singular },
    ...detailFields.map((field) => ({
      key: field.name,
      label: field.label,
      numeric: field.type === 'number',
    })),
  ]);
  const filtered = $derived(
    Boolean(data.q || Object.values(data.filterValues).some(Boolean)),
  );

  const recordQuery = $derived(
    data.barcode
      ? (`?${new URLSearchParams({ barcode: data.barcode })}` as const)
      : '',
  );

  function pageQuery(offset: number) {
    return new URLSearchParams({
      ...data.filterValues,
      ...(data.q ? { q: data.q } : {}),
      ...(data.barcode ? { barcode: data.barcode } : {}),
      offset: String(offset),
    }).toString();
  }
</script>

<svelte:head><title>{config.label} | Argent</title></svelte:head>

<PageHeader title={config.label}>
  {#snippet actions()}
    <a
      class="ui-button"
      href={resolve(`/catalogue/[resource]/[id]${recordQuery}`, {
        resource: data.resource,
        id: 'new',
      })}>New {config.singular}</a
    >
  {/snippet}
</PageHeader>

{#if data.barcode}
  <p class="notice">
    Choose a product to associate with <strong>{data.barcode}</strong>.
  </p>
{/if}

<FilterBar>
  {#if data.barcode}<input
      type="hidden"
      name="barcode"
      value={data.barcode}
    />{/if}
  <label>
    <span>Search</span>
    <input name="q" type="search" value={data.q} maxlength="200" />
  </label>
  {#each config.filters as field (field.name)}
    <CatalogueField
      {field}
      references={data.choices}
      value={data.filterValues[field.name]}
      filter
    />
  {/each}
</FilterBar>

{#snippet reference(record: (typeof data.page.items)[number])}
  <a
    href={resolve(`/catalogue/[resource]/[id]${recordQuery}`, {
      resource: data.resource,
      id: record.id,
    })}>{recordTitle(data.resource, record, data.choices)}</a
  >
{/snippet}

{#if data.page.items.length}
  <DataTable
    label={config.label}
    rows={data.page.items}
    {columns}
    rowKey={(row) => row.id}
  >
    {#snippet cell(row, key)}
      {@const field = detailFields.find((item) => item.name === key)}
      {#if field}{fieldText(field, row[key], data.choices) || 'Unknown'}
      {:else}{@render reference(row)}{/if}
    {/snippet}
    {#snippet record(row)}
      {@render reference(row)}
      <div class="record-meta">
        {#each detailFields as field (field.name)}
          {#if row[field.name] !== null && row[field.name] !== undefined}
            <span
              ><span class="meta-label">{field.label}</span>
              {fieldText(field, row[field.name], data.choices)}</span
            >
          {/if}
        {/each}
      </div>
    {/snippet}
  </DataTable>
{:else}
  <StateView
    kind="empty"
    title={filtered || data.page.offset > 0
      ? 'No matching records'
      : 'No records yet'}
    description={filtered
      ? 'Change the search or filters to broaden the results.'
      : undefined}
  />
{/if}
<Pagination
  total={data.page.total}
  offset={data.page.offset}
  limit={data.page.limit}
>
  {#snippet previous()}
    <a
      href={resolve(
        `/catalogue/[resource]?${pageQuery(Math.max(0, data.page.offset - data.page.limit))}`,
        { resource: data.resource },
      )}>Previous</a
    >
  {/snippet}
  {#snippet next()}
    <a
      href={resolve(
        `/catalogue/[resource]?${pageQuery(data.page.offset + data.page.limit)}`,
        { resource: data.resource },
      )}>Next</a
    >
  {/snippet}
</Pagination>
