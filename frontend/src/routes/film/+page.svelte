<script lang="ts">
  import { resolve } from '$app/paths';
  import { age, place, states, type Roll } from '$lib/film/types';
  import { locationLabel } from '$lib/operations';
  import DataTable from '$lib/ui/DataTable.svelte';
  import FilterBar from '$lib/ui/FilterBar.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const heading = $derived(
    data.view === 'queue'
      ? 'Exposed-film queue'
      : data.view === 'fridge'
        ? 'Refrigerator inventory'
        : data.camera
          ? 'Select a roll to load'
          : 'Film rolls',
  );
  const columns = $derived([
    { key: 'roll', label: 'Roll' },
    { key: 'state', label: 'State' },
    { key: 'location', label: 'Physical position' },
    {
      key: 'date',
      label: data.view === 'queue' ? 'Exposure age' : 'Expiration',
    },
  ]);

  function pageLink(offset: number) {
    const filters = Object.fromEntries(
      Object.entries(data.filters).filter(
        ([key]) =>
          !['limit', 'queue', 'refrigerator', 'compatible_camera_id'].includes(
            key,
          ),
      ),
    );
    return new URLSearchParams({
      ...filters,
      offset: String(offset),
      ...(data.view ? { view: data.view } : {}),
      ...(data.camera ? { load_camera: data.camera } : {}),
    });
  }
  function detail(roll: Roll) {
    return data.camera
      ? resolve(
          `/film/[id]?load_camera=${encodeURIComponent(data.camera)}#load`,
          { id: roll.id },
        )
      : data.filters.lot_id
        ? resolve('/film/[id]?place=1', { id: roll.id })
        : data.filters.lot_id
          ? resolve('/film/[id]?place=1', { id: roll.id })
          : resolve('/film/[id]', { id: roll.id });
  }
</script>

<svelte:head><title>{heading} | Argent</title></svelte:head>
<PageHeader
  title={heading}
  description={data.view === 'queue'
    ? 'Higher priority first, then oldest known exposure.'
    : 'Rolls with the earliest known expiration appear first.'}
>
  {#snippet actions()}
    <a class="ui-button" href={resolve('/film?register=1')}
      >Register existing film</a
    >
    <a
      class="ui-button"
      data-variant="secondary"
      href={resolve(
        `/catalogue/scan?target=film${data.camera ? `&camera=${encodeURIComponent(data.camera)}` : ''}`,
      )}>Scan product</a
    >
  {/snippet}
</PageHeader>

{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>{/if}
{#if data.register && !data.filters.lot_id}
  <section class="catalogue-panel">
    <SectionHeader
      title="Register a physical roll"
      description="Leave unknown acquisition and exposure information blank."
    />
    <form method="POST" action="?/register&register=1" class="editor">
      <input
        type="hidden"
        name="request_id"
        value={form?.values?.request_id ?? data.requestId}
      />
      <div class="form-grid">
        <label
          >Film product<select
            name="product_id"
            required
            value={form?.values?.product_id ?? ''}
          >
            <option value="">Select a roll-film product</option>
            {#each data.products as product (product.id)}<option
                value={product.id}>{product.name} · {product.format}</option
              >{/each}
          </select></label
        >
        <label
          >Known state<select
            name="state"
            value={form?.values?.state ?? 'unexposed'}
          >
            {#each ['unexposed', 'partially_exposed', 'exposed', 'awaiting_development'] as state (state)}<option
                value={state}>{states[state]}</option
              >{/each}
          </select></label
        >
        <label
          >Acquired on<input
            type="date"
            name="acquired_on"
            value={form?.values?.acquired_on ?? ''}
          /></label
        >
        <label
          >Expires on<input
            type="date"
            name="expiration_date"
            value={form?.values?.expiration_date ?? ''}
          /></label
        >
        <label
          >Emulsion batch<input
            name="emulsion_batch"
            value={form?.values?.emulsion_batch ?? ''}
          /></label
        >
        <label
          >Owner reference<input
            name="owner_reference"
            value={form?.values?.owner_reference ?? ''}
          /></label
        >
        <label
          >Physical location<select
            name="location_id"
            value={form?.values?.location_id ?? ''}
          >
            <option value="">Unknown</option>
            {#each data.locations.filter((item) => item.active) as location (location.id)}<option
                value={location.id}>{locationLabel(location)}</option
              >{/each}
          </select></label
        >
        <label
          >Notes<textarea name="notes" value={form?.values?.notes ?? ''}
          ></textarea></label
        >
      </div>
      <details open={Boolean(form?.error)}>
        <summary>Known shooting details (optional)</summary>
        <div class="form-grid">
          <label
            >Known exposure index<input
              type="number"
              min="1"
              name="exposure_ei"
              value={form?.values?.exposure_ei ?? ''}
            /></label
          >
          <label
            >Shooting started (UTC)<input
              type="datetime-local"
              name="exposure_started"
              value={form?.values?.exposure_started ?? ''}
            /></label
          >
          <label
            >Shooting ended (UTC)<input
              type="datetime-local"
              name="exposed_at"
              value={form?.values?.exposed_at ?? ''}
            /></label
          >
          <label
            >Approximate exposed frames<input
              type="number"
              min="0"
              name="exposure_frames"
              value={form?.values?.exposure_frames ?? ''}
            /></label
          >
          <label
            >Known project<select
              name="exposure_project"
              value={form?.values?.exposure_project ?? ''}
            >
              <option value="">Unknown</option>
              {#each data.projects as project (project.id)}<option
                  value={project.id}>{project.name}</option
                >{/each}
            </select></label
          >
          <label
            >Photographic intention<input
              name="exposure_intention"
              value={form?.values?.exposure_intention ?? ''}
            /></label
          >
        </div>
      </details>
      <button type="submit">Register roll</button>
    </form>
  </section>
{/if}
{#if data.filters.lot_id && data.rolls.total === 0}
  <section class="catalogue-panel">
    <SectionHeader
      title="Reconcile a legacy film lot"
      description="Confirm the historical package contents before creating physical rolls."
    />
    <form
      method="POST"
      action={`?/materialize&lot_id=${encodeURIComponent(data.filters.lot_id)}`}
      class="filters"
    >
      <input type="hidden" name="lot_id" value={data.filters.lot_id} />
      <input
        type="hidden"
        name="request_id"
        value={form?.values?.request_id ?? data.requestId}
      />
      <label
        >Physical rolls per package<input
          type="number"
          name="rolls_per_package"
          min="1"
          max="1000"
          required
          value={form?.values?.rolls_per_package ?? ''}
        /></label
      >
      <button type="submit">Reconcile lot</button>
    </form>
  </section>
{/if}

<FilterBar>
  {#each ['lot_id', 'product_id', 'project_id', 'camera_id', 'available'] as key (key)}
    {#if data.filters[key]}<input
        type="hidden"
        name={key}
        value={data.filters[key]}
      />{/if}
  {/each}
  {#if data.view}<input type="hidden" name="view" value={data.view} />{/if}
  {#if data.camera}<input
      type="hidden"
      name="load_camera"
      value={data.camera}
    />{/if}
  <label
    >Search rolls<input
      type="search"
      name="q"
      maxlength="200"
      value={data.filters.q ?? ''}
      placeholder="Stock, roll, camera, project or location"
    /></label
  >
  <label
    >State<select name="state" value={data.filters.state ?? ''}>
      <option value="">All states</option>
      {#each Object.entries(states) as [key, label] (key)}<option value={key}
          >{label}</option
        >{/each}
    </select></label
  >
  <label
    >Physical location<select
      name="location_id"
      value={data.filters.location_id ?? ''}
    >
      <option value="">All locations</option>
      {#each data.locations as location (location.id)}<option
          value={location.id}>{locationLabel(location)}</option
        >{/each}
    </select></label
  >
  {#if data.containers.length}
    <label
      >Numbered storage position
      <select name="container_id" value={data.filters.container_id ?? ''}>
        <option value="">All containers</option>
        {#each data.containers as item (item.id)}
          <option value={item.id}
            >{item.code} · {data.locations.find(
              (location) => location.id === item.location_id,
            )?.code ?? 'Unknown location'}</option
          >
        {/each}
      </select>
    </label>
  {/if}
</FilterBar>

{#if Object.keys(data.filters).some((key) => !['limit', 'offset', 'queue', 'refrigerator', 'compatible_camera_id'].includes(key))}
  <div>
    <a
      href={data.view === 'queue'
        ? resolve('/film?view=queue')
        : data.view === 'fridge'
          ? resolve('/film?view=fridge')
          : resolve('/film')}>Clear filters</a
    >
  </div>
{/if}

{#snippet identity(roll: Roll)}
  <!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- the detail helper resolves the typed route -->
  <a class="technical" href={detail(roll)}>{roll.code}</a>
  <div>{roll.stock_name} · {roll.format}</div>
{/snippet}
{#snippet stateMark(roll: Roll)}
  <StatusMark
    label={states[roll.state] ?? roll.state}
    tone={roll.available
      ? 'success'
      : roll.state === 'lost' || roll.state === 'discarded'
        ? 'danger'
        : 'neutral'}
  />
{/snippet}
{#if data.rolls.items.length}
  <DataTable
    label={heading}
    rows={data.rolls.items}
    {columns}
    rowKey={(roll) => roll.id}
  >
    {#snippet cell(roll, key)}
      {#if key === 'roll'}{@render identity(roll)}
      {:else if key === 'state'}{@render stateMark(roll)}
      {:else if key === 'location'}{place(roll)}
      {:else if data.view === 'queue'}{age(roll.exposed_at, data.now)} · Priority
        {roll.priority}
      {:else}<span class="technical">{roll.expiration_date ?? 'Unknown'}</span
        >{/if}
    {/snippet}
    {#snippet record(roll)}
      {@render identity(roll)}
      <div class="record-meta">
        {@render stateMark(roll)} <span>{place(roll)}</span>
      </div>
      <p class="muted">
        {data.view === 'queue'
          ? `${age(roll.exposed_at, data.now)} · Priority ${roll.priority}`
          : `Expiry ${roll.expiration_date ?? 'unknown'}`}
      </p>
    {/snippet}
  </DataTable>
{:else}
  <StateView
    kind="empty"
    title={data.view === 'queue'
      ? 'No exposed rolls in the queue'
      : 'No matching film rolls'}
  />
{/if}
<Pagination
  total={data.rolls.total}
  offset={data.rolls.offset}
  limit={data.rolls.limit}
>
  {#snippet previous()}<a
      href={resolve(
        `/film?${pageLink(Math.max(0, data.rolls.offset - data.rolls.limit))}`,
      )}>Previous</a
    >{/snippet}
  {#snippet next()}<a
      href={resolve(`/film?${pageLink(data.rolls.offset + data.rolls.limit)}`)}
      >Next</a
    >{/snippet}
</Pagination>
