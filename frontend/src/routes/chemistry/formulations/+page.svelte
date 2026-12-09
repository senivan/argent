<script lang="ts">
  import { resolve } from '$app/paths';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
  const columns = [
    { key: 'name', label: 'Formulation' },
    { key: 'purpose', label: 'Solution purpose' },
    { key: 'revision', label: 'Latest version' },
  ];
  const query = (offset: number) =>
    new URLSearchParams({ q: data.q, offset: String(offset) });
</script>

<svelte:head><title>Formulations | Argent</title></svelte:head>
<PageHeader title="Formulation library">
  {#snippet actions()}<a
      class="ui-button"
      href={resolve('/chemistry/formulations?create=1')}>New formulation</a
    >{/snippet}
</PageHeader>
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>{/if}
{#if data.create || form?.error}
  <form method="POST" class="catalogue-panel editor">
    <div class="form-grid">
      <label
        >Formulation name<input
          name="name"
          required
          maxlength="200"
          value={form?.values?.name ?? ''}
        /></label
      >
      <label
        >Solution purpose<select
          name="purpose"
          value={form?.values?.purpose ?? 'working'}
        >
          <option value="working">Working solution</option><option value="stock"
            >Stock solution</option
          ><option value="replenisher">Replenisher</option>
        </select></label
      >
      <label
        >Description<textarea
          name="description"
          value={form?.values?.description ?? ''}
        ></textarea></label
      >
    </div>
    <button type="submit">Create formulation</button>
  </form>
{/if}
<FilterBar
  ><label
    >Search<input
      type="search"
      name="q"
      value={data.q}
      maxlength="200"
    /></label
  ></FilterBar
>
{#if data.records.items.length}
  <DataTable
    label="Formulations"
    rows={data.records.items}
    {columns}
    rowKey={(row) => row.id}
  >
    {#snippet cell(row, key)}
      {#if key === 'name'}<a
          href={resolve('/chemistry/formulations/[id]', { id: row.id })}
          >{row.name}</a
        >
      {:else if key === 'purpose'}{row.purpose}
      {:else}{row.latest_revision === null
          ? 'Unpublished'
          : `Version ${row.latest_revision}`}{/if}
    {/snippet}
    {#snippet record(row)}
      <a href={resolve('/chemistry/formulations/[id]', { id: row.id })}
        >{row.name}</a
      >
      <div class="record-meta">
        <span>{row.purpose}</span><span
          >{row.latest_revision === null
            ? 'Unpublished'
            : `Version ${row.latest_revision}`}</span
        >
      </div>
    {/snippet}
  </DataTable>
{:else}<StateView kind="empty" title="No matching formulations" />{/if}
<Pagination
  total={data.records.total}
  offset={data.records.offset}
  limit={data.records.limit}
>
  {#snippet previous()}<a
      href={resolve(
        `/chemistry/formulations?${query(Math.max(0, data.records.offset - data.records.limit))}`,
      )}>Previous</a
    >{/snippet}
  {#snippet next()}<a
      href={resolve(
        `/chemistry/formulations?${query(data.records.offset + data.records.limit)}`,
      )}>Next</a
    >{/snippet}
</Pagination>
