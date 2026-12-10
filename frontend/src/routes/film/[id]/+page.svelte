<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import type { Snippet } from 'svelte';
  import { age, place, range, stamp, states, words } from '$lib/film/types';
  import PlacementField from '$lib/film/PlacementField.svelte';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import Timeline from '$lib/ui/Timeline.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const roll = $derived(data.roll);
  const fresh = $derived(
    ['unexposed', 'partially_exposed'].includes(roll.state),
  );
  const exposed = $derived(
    ['exposed', 'awaiting_development'].includes(roll.state),
  );
  const stored = $derived(
    fresh || exposed || (roll.state === 'developed' && !roll.archived),
  );
  const terminal = $derived(['lost', 'discarded'].includes(roll.state));
  const active = $derived(roll.assignments.find((item) => !item.unloaded_at));
  const operations: Record<string, string> = {
    register: 'Registered existing roll',
    materialize: 'Reconciled legacy lot',
    goods_receipt: 'Received from purchase',
    registration: 'Registered from inventory lot',
    load: 'Loaded camera',
    finish: 'Unloaded camera',
    store: 'Stored film',
    queue: 'Updated development priority',
    develop: 'Recorded external development',
    archive: 'Archived negatives',
    correct: 'Recorded correction',
    relocate_container: 'Moved storage container',
  };
  const confirmations: Record<string, string> = {
    store: 'Storage destination recorded.',
    load: 'Camera assignment recorded.',
    finish: 'Camera unloaded.',
    queue: 'Development priority saved.',
    develop: 'External development recorded.',
    archive: 'Archive position recorded.',
    correct: 'Correction recorded.',
  };
  const confirmation = $derived(
    confirmations[page.url.searchParams.get('saved') ?? ''],
  );
  const opValues = (op: string) =>
    form?.values?.operation === op ? form.values : undefined;
</script>

<svelte:head><title>{roll.code} | Argent</title></svelte:head>
<PageHeader
  title={roll.code}
  description={`${roll.stock_name} · ${roll.format} · ${roll.product_name}`}
>
  {#snippet actions()}<a
      class="ui-button"
      data-variant="secondary"
      href={roll.lot_id
        ? resolve(`/film?lot_id=${roll.lot_id}`)
        : resolve('/film')}>Film rolls</a
    >{/snippet}
</PageHeader>
<a href={resolve(`/photography?roll=${roll.id}`)}>Frame contact sheet</a>
<a href={resolve(`/chemistry/batches?roll_id=${roll.id}`)}
  >Development batch history</a
>
{#if confirmation}<Notice tone="success" announce>{confirmation}</Notice>{/if}
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>{/if}
<div class="inline-actions">
  <StatusMark
    label={states[roll.state]}
    tone={roll.available ? 'success' : terminal ? 'danger' : 'info'}
  />
  {#if roll.archived}<StatusMark
      label="Physically archived"
      tone="success"
    />{/if}
</div>
<DetailFields
  fields={[
    { label: 'Physical position', value: place(roll), technical: true },
    { label: 'Emulsion batch', value: roll.emulsion_batch, technical: true },
    { label: 'Acquired', value: roll.acquired_on, technical: true },
    { label: 'Expiration', value: roll.expiration_date, technical: true },
    { label: 'Owner reference', value: roll.owner_reference },
    ...(exposed
      ? [
          {
            label: 'Time since exposure',
            value: age(roll.exposed_at, data.now),
          },
        ]
      : []),
  ]}
/>
{#if roll.notes}<p>{roll.notes}</p>{/if}
<div class="inline-actions">
  <a
    href={resolve('/catalogue/[resource]/[id]', {
      resource: 'film-stocks',
      id: roll.film_stock_id,
    })}>View film stock</a
  >
  <a
    href={resolve('/catalogue/[resource]/[id]', {
      resource: 'products',
      id: roll.product_id,
    })}>View retail product</a
  >
  {#if roll.lot_id}<a
      href={resolve(`/inventory/movements?lot_id=${roll.lot_id}`)}
      >View acquisition lot</a
    >{/if}
</div>

{#snippet operation(
  op: string,
  title: string,
  submit: string,
  content: Snippet<[Record<string, string>]>,
  expanded = false,
)}
  {@const previous = opValues(op)}
  <details open={expanded || Boolean(previous)}>
    <summary>{title}</summary>
    <form method="POST" class="editor">
      <input type="hidden" name="operation" value={op} />
      <input
        type="hidden"
        name="request_id"
        value={previous?.request_id ?? data.requestId}
      />
      {@render content(previous ?? {})}
      <label
        >Notes<textarea name="notes" rows="2" value={previous?.notes ?? ''}
        ></textarea></label
      >
      <button type="submit">{submit}</button>
    </form>
  </details>
{/snippet}

<section class="catalogue-panel editor">
  <SectionHeader title="Roll operations" />
  {#if fresh}
    <div id="load">
      {#snippet load(values: Record<string, string>)}
        <div class="form-grid">
          <label
            >Camera<select
              name="camera_id"
              required
              value={values.camera_id ?? data.camera ?? ''}
            >
              <option value="">Select a compatible camera</option>
              {#each data.cameras as camera (camera.id)}<option
                  value={camera.id}>{camera.code} · {camera.model}</option
                >{/each}
            </select></label
          >
          <label
            >Intended exposure index<input
              name="intended_ei"
              type="number"
              min="1"
              max="100000"
              required
              value={values.intended_ei ?? ''}
            /></label
          >
          <label
            >Project<select name="project_id" value={values.project_id ?? ''}
              ><option value="">None selected</option>
              {#each data.projects as project (project.id)}<option
                  value={project.id}>{project.name}</option
                >{/each}
            </select></label
          >
        </div>
        <p>Confirm {roll.code} from {place(roll)} before loading.</p>
      {/snippet}
      {@render operation(
        'load',
        'Load camera',
        'Confirm loading',
        load,
        Boolean(data.camera),
      )}
      {#if !data.cameras.length}<p class="muted">
          No compatible, unoccupied camera. <a
            href={resolve('/film/lab/[section]', { section: 'cameras' })}
            >View cameras</a
          >
        </p>{/if}
    </div>
  {/if}
  {#if roll.state === 'loaded'}
    {#snippet finish(values: Record<string, string>)}
      <p>
        {roll.code} is loaded in {active?.camera_code ??
          'the selected camera'}{active
          ? ` at intended EI ${active.intended_ei}`
          : ''}.
      </p>
      <div class="form-grid">
        <label
          >Unload as<select name="result" value={values.result ?? 'exposed'}>
            <option value="exposed">Exposed</option><option
              value="partially_exposed">Partially exposed</option
            >
            {#if roll.exposures.length === 0}<option value="unexposed"
                >Unexposed</option
              >{/if}
          </select></label
        >
        <label
          >Actual exposure index<input
            name="actual_ei"
            type="number"
            min="1"
            value={values.actual_ei ?? ''}
          /></label
        >
        <label
          >Approximate frames exposed<input
            name="exposed_frames"
            type="number"
            min="0"
            value={values.exposed_frames ?? ''}
          /></label
        >
        <label
          >Shooting started (UTC)<input
            type="datetime-local"
            name="started_at"
            value={values.started_at ?? ''}
          /></label
        >
        <label
          >Shooting ended (UTC)<input
            type="datetime-local"
            name="ended_at"
            value={values.ended_at ?? ''}
          /></label
        >
        <label
          >Photographic intention<input
            name="intention"
            value={values.intention ?? ''}
          /></label
        >
      </div>
      <PlacementField
        containers={data.containers}
        locations={data.locations}
        initial={values}
      />
    {/snippet}
    {@render operation(
      'finish',
      'Finish shooting or unload',
      'Confirm unload and storage',
      finish,
      true,
    )}
  {/if}
  {#if stored}
    {#snippet storage(values: Record<string, string>)}
      <p>Move {roll.code} from {place(roll)}.</p>
      <PlacementField
        containers={data.containers}
        locations={data.locations}
        initial={values}
      />
    {/snippet}
    {@render operation(
      'store',
      'Store or transfer roll',
      'Confirm destination',
      storage,
      Boolean(page.url.searchParams.get('place')),
    )}
  {/if}
  {#if exposed}
    {#snippet priority(values: Record<string, string>)}
      <label
        >Processing priority<select
          name="priority"
          value={values.priority ?? String(roll.priority)}
        >
          <option value="0">Normal</option><option value="1">Raised</option
          ><option value="2">High</option><option value="3">Urgent</option>
        </select></label
      >
    {/snippet}
    {@render operation(
      'queue',
      'Set development priority',
      'Save priority',
      priority,
    )}
    {#snippet develop(values: Record<string, string>)}
      <p>
        Record what the external laboratory reported. Unknown details can stay
        blank.
      </p>
      <div class="form-grid">
        <label
          >Laboratory<input
            name="laboratory"
            value={values.laboratory ?? ''}
          /></label
        >
        <label
          >Development date<input
            name="developed_on"
            type="date"
            value={values.developed_on ?? ''}
          /></label
        >
        <label
          >Process<input name="process" value={values.process ?? ''} /></label
        >
        <label
          >Developer used<input
            name="developer"
            value={values.developer ?? ''}
          /></label
        >
        <label
          >Duration (s)<input
            name="duration_seconds"
            type="number"
            min="1"
            value={values.duration_seconds ?? ''}
          /></label
        >
        <label
          >Temperature (°C)<input
            name="temperature_c"
            type="number"
            step=".01"
            value={values.temperature_c ?? ''}
          /></label
        >
      </div>
    {/snippet}
    {@render operation(
      'develop',
      'Record external development',
      'Save development record',
      develop,
    )}
  {/if}
  {#if roll.state === 'developed'}
    {#snippet archive(values: Record<string, string>)}
      {#if data.sleeves.length}
        <div class="form-grid">
          <label
            >Binder and sleeve<select
              name="sleeve_id"
              required
              value={values.sleeve_id ?? ''}
            >
              <option value="">Select an empty sleeve</option>
              {#each data.sleeves as sleeve (sleeve.id)}<option
                  value={sleeve.id}
                  >{sleeve.binder_code} / {sleeve.position}</option
                >{/each}
            </select></label
          >
          {#each [['strip_start', 'First strip', 1], ['strip_end', 'Last strip', 1], ['frame_start', 'First frame', 0], ['frame_end', 'Last frame', 0]] as [key, label, min] (key)}
            <label
              >{label}<input
                type="number"
                name={String(key)}
                {min}
                value={values[key] ?? ''}
              /></label
            >
          {/each}
        </div>
      {:else}
        <p>
          No empty compatible sleeves. <a
            href={resolve('/film/lab/[section]', { section: 'archive' })}
            >Manage archive positions</a
          >
        </p>
        <input type="hidden" name="sleeve_id" value="" />
      {/if}
    {/snippet}
    {#if data.sleeves.length}
      {@render operation(
        'archive',
        'Add archive sleeve',
        'Confirm archive position',
        archive,
      )}
    {:else}
      <p>
        No empty compatible sleeves. <a
          href={resolve('/film/lab/[section]', { section: 'archive' })}
          >Manage archive positions</a
        >
      </p>
    {/if}
  {/if}
  {#if !roll.archived}
    {#snippet correction(values: Record<string, string>)}
      <div class="form-grid">
        <label
          >Corrected state<select
            name="state"
            required
            value={values.state ?? ''}
          >
            <option value="">Select a state</option>
            {#each roll.state === 'loaded' || roll.state === 'developed' ? ['lost', 'discarded'] : ['unexposed', 'partially_exposed', 'exposed', 'awaiting_development', 'lost', 'discarded'] as state (state)}
              <option value={state}>{states[state]}</option>
            {/each}
          </select></label
        >
        <label
          >Reason<input
            name="reason"
            required
            value={values.reason ?? ''}
          /></label
        >
      </div>
    {/snippet}
    {@render operation(
      'correct',
      'Record a correction or disposition',
      'Confirm correction',
      correction,
    )}
  {/if}
</section>

<section class="catalogue-panel">
  <SectionHeader title="Lifecycle history" />
  <Timeline
    entries={roll.events.map((event) => ({
      id: event.id,
      datetime: event.occurred_at,
      when: stamp(event.occurred_at),
      title: `${operations[event.operation] ?? words(event.operation)} · ${states[event.new_state]}`,
      detail: [event.actor, event.notes].filter(Boolean).join(' · '),
    }))}
  />
</section>
<section class="catalogue-panel">
  <SectionHeader title="Camera assignments and exposure" />
  <ul class="record-list">
    {#each roll.assignments as item (item.id)}
      {@const exposure = roll.exposures.find(
        (entry) => entry.assignment_id === item.id,
      )}
      <li>
        <strong>{item.camera_code} · Intended EI {item.intended_ei}</strong>
        <div class="record-meta">
          <span>Loaded {stamp(item.loaded_at)}</span><span
            >{item.unloaded_at
              ? `Unloaded ${stamp(item.unloaded_at)}`
              : 'Currently loaded'}</span
          >
        </div>
        <p>
          Actual EI {item.actual_ei ?? 'unknown'} · {item.project_name ??
            'No project recorded'}
        </p>
        {#if exposure}
          <p>
            Shooting {stamp(exposure.started_at)} → {stamp(exposure.ended_at)} · Frames
            {exposure.exposed_frames ?? 'unknown'}
          </p>
          {#if exposure.intention}<p>{exposure.intention}</p>{/if}
          {#if exposure.notes}<p>{exposure.notes}</p>{/if}
        {/if}
        {#if item.notes}<p>{item.notes}</p>{/if}
      </li>
    {/each}
    {#each roll.exposures.filter((item) => !item.assignment_id) as exposure (exposure.id)}
      <li>
        <strong>Previously exposed roll · EI {exposure.ei ?? 'unknown'}</strong>
        <p>
          Shooting {stamp(exposure.started_at)} → {stamp(exposure.ended_at)} · Frames
          {exposure.exposed_frames ?? 'unknown'}
        </p>
        {#if exposure.intention}<p>{exposure.intention}</p>{/if}
        {#if exposure.notes}<p>{exposure.notes}</p>{/if}
      </li>
    {/each}
    {#if !roll.assignments.length && !roll.exposures.length}<li>
        No camera assignment or shooting details recorded.
      </li>{/if}
  </ul>
</section>
<section class="catalogue-panel">
  <SectionHeader title="Storage intervals" />
  <ul class="record-list">
    {#each roll.storage as item (item.id)}
      <li>
        <strong
          >{item.location_code}{item.container_code
            ? ` / ${item.container_code}`
            : ''}</strong
        >
        <p class="technical">
          {stamp(item.placed_at)} → {item.removed_at
            ? stamp(item.removed_at)
            : 'In storage'}
        </p>
      </li>
    {:else}<li>No storage interval recorded.</li>{/each}
  </ul>
</section>
{#if roll.development.length}
  <section class="catalogue-panel">
    <SectionHeader title="External development" />
    {#each roll.development as item (item.id)}
      <DetailFields
        fields={[
          { label: 'Laboratory', value: item.laboratory },
          { label: 'Date', value: item.developed_on, technical: true },
          { label: 'Process', value: item.process },
          { label: 'Developer', value: item.developer },
          {
            label: 'Time',
            value:
              item.duration_seconds === null
                ? null
                : `${item.duration_seconds} s`,
            technical: true,
          },
          {
            label: 'Temperature',
            value:
              item.temperature_c === null ? null : `${item.temperature_c} °C`,
            technical: true,
          },
          { label: 'Notes', value: item.notes },
        ]}
      />
    {/each}
  </section>
{/if}
{#if roll.archive.length}
  <section class="catalogue-panel">
    <SectionHeader title="Physical archive" />
    <ul class="record-list">
      {#each roll.archive as item (item.id)}
        <li>
          <strong>{item.binder_code} / Sleeve {item.position}</strong>
          <p>
            {item.location_code} · Strips {range(
              item.strip_start,
              item.strip_end,
            )} · Frames {range(item.frame_start, item.frame_end)}
          </p>
          <p class="muted">{stamp(item.archived_at)}</p>
          {#if item.notes}<p>{item.notes}</p>{/if}
        </li>
      {/each}
    </ul>
  </section>
{/if}
