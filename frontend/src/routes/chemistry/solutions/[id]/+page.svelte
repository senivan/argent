<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import type { Snippet } from 'svelte';
  import { conditions, words } from '$lib/chemistry/types';
  import { decimal } from '$lib/operations';
  import { unitLabels } from '$lib/solutions/types';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const solution = $derived(data.solution);
  const capacityUnit = $derived(
    solution.capacity_unit ? unitLabels[solution.capacity_unit] : null,
  );
  const amount = (value: string | null) =>
    value === null ? null : `${decimal(value)} ${solution.unit}`;
  const capacity = (value: string | null) =>
    value === null || !capacityUnit
      ? null
      : `${decimal(value)} ${capacityUnit}`;
  const values = (op: string) =>
    form?.values?.operation === op ? form?.values : undefined;
  const bottle = (id: string | null) =>
    data.containers.find((item) => item.id === id)?.code ?? id?.slice(0, 8);
  const location = (id: string | null) =>
    data.locations.find((item) => item.id === id)?.code ?? id?.slice(0, 8);
  const titles: Record<string, string> = {
    withdraw: 'Partial withdrawal',
    one_shot: 'One-shot consumption',
    reuse: 'Reuse',
    dispose: 'Disposal',
    transfer: 'Container transfer',
    replenish: 'Replenishment',
    observe: 'Condition or opening observation',
    ingredient: 'Withdrawn for another preparation or replenishment',
  };
</script>

<svelte:head
  ><title
    >{solution.formulation_name} · {solution.lot_id.slice(0, 8)} | Argent</title
  ></svelte:head
>
<PageHeader
  title={solution.formulation_name}
  description={`${solution.purpose} solution · ${solution.lot_id.slice(0, 8)}`}
>
  {#snippet actions()}
    <a
      class="ui-button"
      data-variant="secondary"
      href={resolve('/chemistry/versions/[id]', { id: solution.version_id })}
      >Published formulation</a
    >
  {/snippet}
</PageHeader>
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>
{:else if page.url.searchParams.has('saved')}<Notice tone="success" announce
    >Solution record saved.</Notice
  >{/if}
<StatusMark
  label={solution.available
    ? 'Available in inventory'
    : Number(solution.remaining_quantity)
      ? 'On hold'
      : 'Depleted'}
  tone={solution.available
    ? 'success'
    : Number(solution.remaining_quantity)
      ? 'warning'
      : 'neutral'}
/>
<DetailFields
  fields={[
    {
      label: 'Physical amount remaining',
      value: amount(solution.remaining_quantity),
      technical: true,
    },
    {
      label: 'Container / location',
      value: solution.container_code
        ? `${solution.container_code} · ${solution.location_code}`
        : 'Unassigned',
    },
    { label: 'Condition', value: solution.condition },
    { label: 'Prepared at', value: solution.prepared_at, technical: true },
    { label: 'Opened on', value: solution.opened_on, technical: true },
    {
      label: 'Expiration date',
      value: solution.expiration_date,
      technical: true,
    },
    { label: 'Expiration guidance', value: solution.expiration_guidance },
    { label: 'Expiration source', value: solution.expiration_source },
    { label: 'Operator', value: solution.operator },
    { label: 'Intended process role', value: words(solution.role) },
    {
      label: 'Preparation temperature',
      value: solution.temperature_c
        ? `${decimal(solution.temperature_c)} °C`
        : null,
      technical: true,
    },
  ]}
/>

<section class="catalogue-panel">
  <SectionHeader title="Preparation record" />
  <DetailFields
    fields={[
      {
        label: 'Requested batch size',
        value: amount(solution.requested_quantity),
        technical: true,
      },
      {
        label: 'Actual final quantity',
        value: `${amount(solution.final_quantity)} · ${solution.final_basis}`,
        technical: true,
      },
      {
        label: 'Initial container / location',
        value: `${bottle(solution.initial_container_id)} · ${location(solution.initial_location_id)}`,
      },
      { label: 'Deviations', value: solution.deviations },
      { label: 'Notes', value: solution.notes },
    ]}
  />
  <ul class="record-list">
    {#each data.planned.ingredients as step (step.id)}
      <li>
        <strong>{step.position}. {step.product_name}</strong>
        <p class="muted">
          Planned {step.quantity === null
            ? 'top-up to the final target'
            : `${decimal(step.quantity)} ${step.unit}`}
        </p>
        {#each solution.ingredients.filter((input) => input.ingredient_id === step.id) as input (input.id)}
          <p class="technical">
            Actual {decimal(input.quantity)}
            {input.unit} from
            <a
              href={resolve('/chemistry/[resource]/[id]', {
                resource: 'lots',
                id: input.lot_id,
              })}>lot {input.lot_id.slice(0, 8)}</a
            >
            · {location(input.source_id)}
          </p>
        {/each}
      </li>
    {/each}
  </ul>
</section>

<section class="catalogue-panel">
  <SectionHeader
    title="Processing capacity"
    description="An estimate based on the recorded limit and usage. The physical quantity is tracked separately."
  />
  <DetailFields
    fields={[
      {
        label: 'Basis',
        value:
          solution.capacity_basis === 'unknown'
            ? 'Unknown'
            : `${solution.capacity_basis}-defined`,
      },
      {
        label: 'Declared capacity',
        value: capacity(solution.capacity_limit),
        technical: true,
      },
      {
        label: 'Recorded cumulative usage',
        value: capacity(solution.capacity_total_used),
        technical: true,
      },
      {
        label: 'Estimated capacity remaining',
        value: capacity(solution.remaining_capacity_estimate),
        technical: true,
      },
      {
        label: 'Use events',
        value: `${solution.use_count}${solution.uses_without_capacity_amount ? ` · ${solution.uses_without_capacity_amount} without measured usage` : ''}`,
      },
      {
        label: 'Film-equivalent or area definition',
        value: solution.capacity_definition,
      },
      { label: 'Capacity source', value: solution.capacity_source },
    ]}
  />
  {#if solution.capacity_limit !== null && solution.remaining_capacity_estimate === null}
    <p class="muted">
      The remaining estimate is unavailable after a physical quantity change,
      replenishment, or a use with an unknown amount.
    </p>
  {/if}
</section>

{#snippet editor(
  action: string,
  label: string,
  submit: string,
  fields: Snippet<[Record<string, string>]>,
  dangerous = false,
)}
  {@const prior = values(action)}
  <details open={Boolean(prior)} class="catalogue-panel">
    <summary>{label}</summary>
    <form method="POST" class="editor">
      <input type="hidden" name="operation" value={action} />
      <input
        type="hidden"
        name="request_id"
        value={prior?.request_id ?? data.requestId}
      />
      {@render fields(prior ?? {})}
      <div class="form-grid">
        <label
          >Operator<input
            name="actor"
            value={prior?.actor ?? ''}
            placeholder="local-operator"
          /></label
        >
        <label
          >Notes<textarea name="notes" value={prior?.notes ?? ''}
          ></textarea></label
        >
      </div>
      <button data-variant={dangerous ? 'destructive' : 'primary'} type="submit"
        >{submit}</button
      >
    </form>
  </details>
{/snippet}
{#snippet useFields(action: string, values: Record<string, string>)}
  <div class="form-grid">
    {#if action === 'one_shot'}
      <p>
        One-shot use consumes the entire {amount(solution.remaining_quantity)}.
      </p>
      <input
        type="hidden"
        name="quantity"
        value={solution.remaining_quantity}
      />
    {:else}
      <label
        >{action === 'reuse' ? 'Actual loss, if measured' : 'Amount withdrawn'} ({solution.unit})
        <input
          name="quantity"
          type="number"
          min=".000001"
          step=".000001"
          required={action === 'withdraw'}
          value={values.quantity ?? ''}
        />
      </label>
    {/if}
    {#if capacityUnit}<label
        >Processing usage ({capacityUnit})<input
          name="capacity_used"
          type="number"
          min="0"
          step=".000001"
          value={values.capacity_used ?? ''}
        /></label
      >{/if}
    <label
      >Reason or reference<input
        name="reason"
        value={values.reason ?? ''}
      /></label
    >
  </div>
{/snippet}
<SectionHeader title="Solution operations" />
{#if solution.available}
  {#each [['withdraw', 'Record partial withdrawal', 'Confirm withdrawal'], ['reuse', 'Record reuse', 'Save reuse'], ['one_shot', 'Record one-shot use', 'Confirm one-shot use']] as [action, label, submit] (action)}
    {#snippet controls(values: Record<string, string>)}{@render useFields(
        action,
        values,
      )}{/snippet}
    {@render editor(action, label, submit, controls, action === 'one_shot')}
  {/each}
  {#snippet transfer(values: Record<string, string>)}
    <p>
      Move all {amount(solution.remaining_quantity)} to a different container. The
      lot identity and preparation record follow the solution.
    </p>
    <label
      >Destination container<select
        name="container_id"
        required
        value={values.container_id ?? ''}
      >
        <option value="">Select an unassigned container</option>
        {#each data.containers.filter((item) => !item.lot_id && item.active) as item (item.id)}
          <option value={item.id}>{item.code} · {item.location_code}</option>
        {/each}
      </select></label
    >
  {/snippet}
  {@render editor(
    'transfer',
    'Transfer to another container',
    'Confirm container transfer',
    transfer,
  )}
  {#if data.replenishers.length}
    {#snippet replenish(values: Record<string, string>)}
      <div class="form-grid">
        <label
          >Prepared replenisher lot<select
            name="replenisher_lot_id"
            required
            value={values.replenisher_lot_id ?? ''}
          >
            <option value="">Choose the documented replenisher</option>
            {#each data.replenishers as item (item.lot_id)}<option
                value={item.lot_id}
                >{item.formulation_name} · {item.container_code} · {amount(
                  item.remaining_quantity,
                )}</option
              >{/each}
          </select></label
        >
        <label
          >Amount withdrawn from replenisher ({solution.unit})<input
            name="quantity"
            type="number"
            min=".000001"
            step=".000001"
            required
            value={values.quantity ?? ''}
          /></label
        >
        <label
          >Actual final amount in this container ({solution.unit})<input
            name="final_quantity"
            type="number"
            min=".000001"
            step=".000001"
            required
            value={values.final_quantity ?? ''}
          /></label
        >
        <label
          >Recorded reason or source<input
            name="reason"
            required
            value={values.reason ?? ''}
          /></label
        >
      </div>
    {/snippet}
    {@render editor(
      'replenish',
      'Record replenishment',
      'Confirm replenishment',
      replenish,
    )}
  {/if}
{/if}
{#if Number(solution.remaining_quantity) > 0}
  {#snippet dispose(values: Record<string, string>)}
    <div class="form-grid">
      <label
        >Amount disposed ({solution.unit})<input
          type="number"
          min=".000001"
          step=".000001"
          name="quantity"
          required
          value={values.quantity ?? ''}
        /></label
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
  {@render editor(
    'dispose',
    'Record disposal',
    'Confirm recorded disposal',
    dispose,
    true,
  )}
{/if}
{#snippet observe(values: Record<string, string>)}
  <div class="form-grid">
    <label
      >Opened on<input
        type="date"
        name="opened_on"
        value={values.opened_on ?? solution.opened_on ?? ''}
      /></label
    >
    <label
      >Condition<select
        name="condition"
        value={values.condition ?? solution.condition}
      >
        {#each conditions as condition (condition)}<option value={condition}
            >{condition}</option
          >{/each}
      </select></label
    >
    <label
      >Observation or correction reason<input
        name="reason"
        required
        value={values.reason ?? ''}
      /></label
    >
  </div>
{/snippet}
{@render editor(
  'observe',
  'Record opening or condition',
  'Save observation',
  observe,
)}
<section class="catalogue-panel">
  <SectionHeader title="Usage and storage history" />
  <ul class="record-list">
    {#each solution.events as event (event.id)}
      <li>
        <strong>{titles[event.action] ?? words(event.action)}</strong>
        <div class="record-meta">
          <span>{event.occurred_at}</span><span>{event.actor}</span>
        </div>
        {#if event.quantity !== null}<p class="technical">
            Quantity {amount(event.quantity)}
          </p>{/if}
        {#if event.final_quantity !== null}<p class="technical">
            Actual final amount {amount(event.final_quantity)}
          </p>{/if}
        {#if event.capacity_used !== null}<p>
            Processing usage {capacity(event.capacity_used)}
          </p>{/if}
        {#if event.from_container_id}<p>
            From {bottle(event.from_container_id)} · {location(
              event.from_location_id,
            )}
          </p>{/if}
        {#if event.to_container_id}<p>
            To {bottle(event.to_container_id)} · {location(
              event.to_location_id,
            )}
          </p>{/if}
        {#if event.related_lot_id}<a
            href={resolve('/chemistry/solutions/[id]', {
              id: event.related_lot_id,
            })}>Related prepared lot {event.related_lot_id.slice(0, 8)}</a
          >{/if}
        {#if event.opened_on}<p>Opened {event.opened_on}</p>{/if}
        {#if event.condition}<p>Condition {event.condition}</p>{/if}
        {#if event.reason}<p>{event.reason}</p>{/if}
        {#if event.notes}<p>{event.notes}</p>{/if}
      </li>
    {:else}<li>No operations recorded after preparation.</li>{/each}
  </ul>
  <a href={resolve(`/inventory/movements?lot_id=${solution.lot_id}`)}
    >Inventory movement history</a
  >
</section>
