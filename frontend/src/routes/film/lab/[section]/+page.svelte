<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import {
    categories,
    containerKinds,
    equipmentStatuses,
    formats,
    protectionStates,
    states,
    words,
    type Container,
    type Equipment,
    type Project,
  } from '$lib/film/types';
  import { locationLabel } from '$lib/operations';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const headings = {
    cameras: 'Cameras',
    equipment: 'Equipment',
    storage: 'Storage containers',
    projects: 'Photographic projects',
    archive: 'Physical negative archive',
  };
  const title = $derived(headings[data.section]);
  const locationCode = (id: string | null) =>
    data.locations.find((item) => item.id === id)?.code ?? 'Unknown';
  const prior = (key?: string) =>
    (form?.values?.record_id || undefined) === key ? (form?.values ?? {}) : {};
</script>

<svelte:head><title>{title} | Argent</title></svelte:head>
<PageHeader {title} />
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>
{:else if page.url.searchParams.has('saved')}<Notice tone="success" announce
    >Record saved.</Notice
  >{/if}

{#snippet formatChoices(current: string[])}
  <fieldset class="ops-fieldset">
    <legend>Supported film formats</legend>
    <div class="inline-actions">
      {#each formats as format (format)}
        <label
          ><input
            type="checkbox"
            name="formats"
            value={format}
            checked={current.includes(format)}
          />
          {format}</label
        >
      {/each}
    </div>
  </fieldset>
{/snippet}

{#snippet locationChoice(current: string | null | undefined, required = false)}
  <label
    >Physical location<select
      name="location_id"
      {required}
      value={current ?? ''}
    >
      <option value="">{required ? 'Choose a location' : 'Unknown'}</option>
      {#each data.locations.filter((item) => item.active || item.id === current) as location (location.id)}
        <option value={location.id}>{locationLabel(location)}</option>
      {/each}
    </select></label
  >
{/snippet}

{#snippet productChoice(current: string | null | undefined)}
  <label
    >Catalogue product<select name="product_id" value={current ?? ''}>
      <option value="">None linked</option>
      {#each data.products as product (product.id)}<option value={product.id}
          >{product.name}</option
        >{/each}
    </select></label
  >
{/snippet}

{#snippet equipmentForm(item?: Equipment)}
  {@const values = prior(item?.id)}
  <form class="editor" method="POST">
    {#if item}<input type="hidden" name="record_id" value={item.id} />{/if}
    <div class="form-grid">
      <label
        >Equipment identifier<input
          name="code"
          required
          value={values.code ?? item?.code ?? ''}
        /></label
      >
      {#if data.section === 'equipment'}
        <label
          >Equipment category<select
            name="category"
            value={values.category ?? item?.category ?? 'other'}
            required
          >
            {#each categories.filter((category) => item?.category === 'camera' || category !== 'camera') as category (category)}<option
                value={category}>{words(category)}</option
              >{/each}
          </select></label
        >
      {/if}
      <label
        >Manufacturer<input
          name="manufacturer"
          required
          value={values.manufacturer ?? item?.manufacturer ?? ''}
        /></label
      >
      <label
        >Model<input
          name="model"
          required
          value={values.model ?? item?.model ?? ''}
        /></label
      >
      <label
        >Serial number<input
          name="serial_number"
          value={values.serial_number ?? item?.serial_number ?? ''}
        /></label
      >
      <label
        >Acquisition date<input
          type="date"
          name="acquired_on"
          value={values.acquired_on ?? item?.acquired_on ?? ''}
        /></label
      >
      <label
        >Operational status<select
          name="status"
          value={values.status ?? item?.status ?? 'operational'}
        >
          {#each equipmentStatuses as status (status)}<option value={status}
              >{words(status)}</option
            >{/each}
        </select></label
      >
      {@render locationChoice(values.location_id ?? item?.location_id)}
      {@render productChoice(
        values.product_id ??
          item?.product_id ??
          (!item ? data.prefillProduct : null),
      )}
      <label
        >Inventory lot reference<input
          name="lot_id"
          value={values.lot_id ??
            item?.lot_id ??
            (!item ? data.prefillLot : '') ??
            ''}
          readonly={Boolean(item)}
        /></label
      >
    </div>
    {#if data.section === 'cameras' || item?.category === 'camera'}
      {@render formatChoices(
        values.formats?.split(',') ?? item?.camera?.formats ?? [],
      )}
      <div class="form-grid">
        <label
          >Lens mount<input
            name="lens_mount"
            value={values.lens_mount ?? item?.camera?.lens_mount ?? ''}
          /></label
        >
        <label
          >Fixed lens<input
            name="fixed_lens"
            value={values.fixed_lens ?? item?.camera?.fixed_lens ?? ''}
          /></label
        >
        <label
          >Camera notes<textarea
            name="camera_notes"
            value={values.camera_notes ?? item?.camera?.notes ?? ''}
          ></textarea></label
        >
      </div>
    {:else}
      <p class="muted">
        Use the <a href={resolve('/film/lab/[section]', { section: 'cameras' })}
          >Cameras page</a
        > to register a new camera.
      </p>
    {/if}
    <label
      >Notes<textarea name="notes" value={values.notes ?? item?.notes ?? ''}
      ></textarea></label
    >
    <button type="submit"
      >{item
        ? 'Save equipment'
        : data.section === 'cameras'
          ? 'Add camera'
          : 'Add equipment'}</button
    >
  </form>
{/snippet}

{#snippet containerForm(item?: Container)}
  {@const values = prior(item?.id)}
  <form class="editor" method="POST">
    {#if item}<input type="hidden" name="record_id" value={item.id} />{/if}
    <div class="form-grid">
      <label
        >Container identifier<input
          name="code"
          required
          value={values.code ?? item?.code ?? ''}
        /></label
      >
      <label
        >Container type<select
          name="kind"
          value={values.kind ?? item?.kind ?? 'tray_position'}
        >
          {#each containerKinds as kind (kind)}<option value={kind}
              >{words(kind)}</option
            >{/each}
        </select></label
      >
      <label
        >Capacity<input
          type="number"
          name="capacity"
          min="1"
          max="1000"
          required
          value={values.capacity ?? String(item?.capacity ?? 1)}
        /></label
      >
      {@render locationChoice(values.location_id ?? item?.location_id, true)}
      {#each [['light_protection', 'Light protection', item?.light_protection], ['moisture_barrier', 'Moisture barrier', item?.moisture_barrier], ['mechanical_protection', 'Mechanical protection', item?.mechanical_protection]] as [key, label, current] (key)}
        {#if key}
          <label
            >{label}<select
              name={key}
              value={values[key] ?? current ?? 'unknown'}
            >
              {#each protectionStates as status (status)}<option value={status}
                  >{words(status)}</option
                >{/each}
            </select></label
          >
        {/if}
      {/each}
      <label
        >Status<select
          name="active"
          value={values.active ?? String(item?.active ?? true)}
          ><option value="true">Active</option><option value="false"
            >Inactive</option
          ></select
        ></label
      >
    </div>
    {@render formatChoices(values.formats?.split(',') ?? item?.formats ?? [])}
    <label
      >Protection evidence or notes<textarea
        name="protection_notes"
        value={values.protection_notes ?? item?.protection_notes ?? ''}
      ></textarea></label
    >
    <button type="submit">{item ? 'Save container' : 'Add container'}</button>
  </form>
{/snippet}

{#snippet projectForm(project?: Project)}
  {@const values = prior(project?.id)}
  <form class="editor" method="POST">
    {#if project}<input
        type="hidden"
        name="record_id"
        value={project.id}
      />{/if}
    <div class="form-grid">
      <label
        >Project name<input
          name="name"
          required
          value={values.name ?? project?.name ?? ''}
        /></label
      >
      <label
        >Start date<input
          name="start_on"
          type="date"
          value={values.start_on ?? project?.start_on ?? ''}
        /></label
      >
      <label
        >End date<input
          name="end_on"
          type="date"
          value={values.end_on ?? project?.end_on ?? ''}
        /></label
      >
      <label
        >Status<select
          name="active"
          value={values.active ?? String(project?.active ?? true)}
          ><option value="true">Active</option><option value="false"
            >Inactive</option
          ></select
        ></label
      >
    </div>
    <label
      >Description<textarea
        name="notes"
        value={values.notes ?? project?.description ?? ''}
      ></textarea></label
    >
    <button type="submit">{project ? 'Save project' : 'Add project'}</button>
  </form>
{/snippet}

{#if data.section === 'cameras' || data.section === 'equipment'}
  <details
    class="catalogue-panel"
    open={Boolean(data.prefillLot || (form?.error && !form.values?.record_id))}
  >
    <summary
      >{data.section === 'cameras'
        ? 'Register a camera'
        : 'Register equipment'}</summary
    >
    {@render equipmentForm()}
  </details>
  {#if data.equipment.length}
    <ul class="record-list">
      {#each data.equipment as item (item.id)}
        <li>
          <strong>{item.code} · {item.manufacturer} {item.model}</strong>
          <div class="record-meta">
            <span>{words(item.status)}</span><span
              >{locationCode(item.location_id)}</span
            >
            {#if item.camera}<span>{item.camera.formats.join(', ')}</span
              >{#if item.camera.fixed_lens}<span>{item.camera.fixed_lens}</span
                >{/if}{/if}
          </div>
          {#if item.loaded_roll_id}
            <a
              class="ui-button"
              data-variant="secondary"
              href={resolve('/film/[id]', { id: item.loaded_roll_id })}
              >Finish shooting · {item.loaded_roll_code}</a
            >
          {:else if item.camera && item.status === 'operational'}
            <a
              class="ui-button"
              data-variant="secondary"
              href={resolve(`/film?available=true&load_camera=${item.id}`)}
              >Select a roll to load</a
            >
          {/if}
          <details open={form?.values?.record_id === item.id}>
            <summary>Edit {item.code}</summary>
            {@render equipmentForm(item)}
          </details>
        </li>
      {/each}
    </ul>
  {:else}<StateView kind="empty" title="No equipment registered" />{/if}
{:else if data.section === 'storage'}
  <details
    class="catalogue-panel"
    open={Boolean(form?.error && !form.values?.record_id)}
  >
    <summary>Register a numbered position or pod</summary>
    {@render containerForm()}
  </details>
  {#if data.containers.length}
    <SectionHeader title="Numbered tray positions" />
    <ul class="slot-grid film-slots">
      {#each data.containers.filter((item) => item.kind === 'tray_position') as item (item.id)}
        <li>
          <a class="technical" href={`#container-${item.id}`}>{item.code}</a>
          <StatusMark
            label={!item.active
              ? 'Unavailable'
              : item.occupants.length
                ? 'Occupied'
                : 'Available'}
            tone={item.active && !item.occupants.length ? 'success' : 'neutral'}
          />
        </li>
      {:else}<li>No tray positions configured.</li>{/each}
    </ul>
    <ul class="record-list">
      {#each data.containers as item (item.id)}
        <li id={`container-${item.id}`}>
          <strong>{item.code} · {words(item.kind)}</strong>
          <p>
            {locationCode(item.location_id)} · {item.occupants
              .length}/{item.capacity} occupied · {item.formats.join(', ')}
          </p>
          <div class="record-meta">
            <span>Light protection {item.light_protection}</span><span
              >Moisture barrier {item.moisture_barrier}</span
            ><span>Mechanical protection {item.mechanical_protection}</span>
          </div>
          {#if item.protection_notes}<p>{item.protection_notes}</p>{/if}
          {#each item.occupants as roll (roll.id)}
            <a href={resolve('/film/[id]', { id: roll.id })}
              >{roll.code} · {states[roll.state]}</a
            >
          {/each}
          <details open={form?.values?.record_id === item.id}>
            <summary>Edit {item.code}</summary>
            {@render containerForm(item)}
          </details>
        </li>
      {/each}
    </ul>
  {:else}<StateView
      kind="empty"
      title="No storage containers configured"
    />{/if}
{:else if data.section === 'projects'}
  <details
    class="catalogue-panel"
    open={Boolean(form?.error && !form.values?.record_id)}
  >
    <summary>Create a photographic project</summary>
    {@render projectForm()}
  </details>
  {#if data.projects.length}
    <ul class="record-list">
      {#each data.projects as project (project.id)}
        <li>
          <a href={resolve(`/film?project_id=${project.id}`)}>{project.name}</a>
          <div class="record-meta">
            <span>{project.active ? 'Active' : 'Inactive'}</span><span
              >{project.start_on ?? 'Start unknown'} · {project.end_on ??
                'End unknown'}</span
            >
          </div>
          {#if project.description}<p>{project.description}</p>{/if}
          <details open={form?.values?.record_id === project.id}>
            <summary>Edit project</summary>{@render projectForm(project)}
          </details>
        </li>
      {/each}
    </ul>
  {:else}<StateView kind="empty" title="No projects registered" />{/if}
{:else}
  <details
    class="catalogue-panel"
    open={Boolean(form?.error && form.values?.resource === 'binders')}
  >
    <summary>Add an archive binder</summary>
    <form class="editor" method="POST">
      <input type="hidden" name="resource" value="binders" />
      <div class="form-grid">
        <label
          >Binder identifier<input
            name="code"
            required
            value={form?.values?.code ?? ''}
          /></label
        >
        {@render locationChoice(form?.values?.location_id, true)}
      </div>
      {@render formatChoices(
        form?.values?.resource === 'binders'
          ? form.values.formats.split(',')
          : [],
      )}
      <label
        >Binder notes<textarea
          name="notes"
          value={form?.values?.resource === 'binders' ? form.values.notes : ''}
        ></textarea></label
      >
      <button type="submit">Add binder</button>
    </form>
  </details>
  {#if data.binders.length}
    <details
      class="catalogue-panel"
      open={Boolean(form?.error && form.values?.resource === 'sleeves')}
    >
      <summary>Add a sleeve position</summary>
      <form class="editor" method="POST">
        <input type="hidden" name="resource" value="sleeves" />
        <div class="form-grid">
          <label
            >Binder<select
              name="binder_id"
              required
              value={form?.values?.binder_id ?? ''}
              ><option value="">Choose a binder</option>
              {#each data.binders as binder (binder.id)}<option
                  value={binder.id}>{binder.code}</option
                >{/each}
            </select></label
          >
          <label
            >Sleeve position<input
              type="number"
              name="position"
              min="1"
              required
              value={form?.values?.position ?? ''}
            /></label
          >
          <label
            >Film format<select
              name="format"
              required
              value={form?.values?.format ?? ''}
            >
              <option value="">Choose a format</option>
              {#each formats as format (format)}<option value={format}
                  >{format}</option
                >{/each}
            </select></label
          >
          {@render productChoice(form?.values?.product_id)}
          <label
            >Sleeve notes<textarea
              name="notes"
              value={form?.values?.resource === 'sleeves'
                ? form.values.notes
                : ''}
            ></textarea></label
          >
        </div>
        <button type="submit">Add sleeve</button>
      </form>
    </details>
    {#each data.binders as binder (binder.id)}
      <section class="catalogue-panel">
        <SectionHeader
          title={binder.code}
          description={`${locationCode(binder.location_id)} · ${binder.formats.join(', ')}`}
        />
        {#if binder.notes}<p>{binder.notes}</p>{/if}
        <ul class="record-list">
          {#each data.sleeves.filter((item) => item.binder_id === binder.id) as sleeve (sleeve.id)}
            <li>
              <strong>Sleeve {sleeve.position} · {sleeve.format}</strong>
              {#each sleeve.roll_ids as roll (roll)}<div>
                  <a href={resolve('/film/[id]', { id: roll })}
                    >View archived roll</a
                  >
                </div>
              {:else}<p class="muted">Empty</p>{/each}
              {#if sleeve.notes}<p>{sleeve.notes}</p>{/if}
            </li>
          {:else}<li>No sleeves configured.</li>{/each}
        </ul>
      </section>
    {/each}
  {:else}<StateView kind="empty" title="No binders registered" />{/if}
{/if}
