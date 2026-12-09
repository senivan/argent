<script lang="ts">
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import {
    concentrationUnits,
    conditions,
    forms,
    measures,
    roles,
    words,
    type Documents,
  } from '$lib/chemistry/types';
  import { decimal, locationLabel } from '$lib/operations';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import Timeline from '$lib/ui/Timeline.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const heading = $derived(
    data.resource === 'products'
      ? (data.productName ?? 'Specify a chemical product')
      : data.resource === 'substances'
        ? (data.substance?.name ?? 'New substance')
        : data.resource === 'containers'
          ? (data.container?.code ?? 'New container')
          : data.lot.component_label
            ? `${data.lot.product_name} · ${data.lot.component_label}`
            : data.lot.product_name,
  );
  let extraComponents = $state(0);
  let extraIngredients = $state(0);
  let extraIdentifiers = $state(0);
  const values = (key: string, fallback: string | null | undefined = '') =>
    form?.values?.[key] ?? fallback ?? '';
  const rowCount = (
    prefix: string,
    existing: number,
    extra: number,
    cap: number,
  ) =>
    Math.min(
      cap,
      Math.max(
        existing + 1,
        ...Object.keys(form?.values ?? {})
          .filter((key) => key.startsWith(prefix))
          .map((key) => Number(key.split('_').at(-1)) + 1),
      ) + extra,
    );
  const showEditor = $derived(data.editing || Boolean(form?.error));
</script>

<svelte:head><title>{heading} | Argent</title></svelte:head>
<PageHeader title={heading}>
  {#snippet actions()}
    {#if data.resource !== 'lots' && !showEditor}
      <a
        class="ui-button"
        href={resolve('/chemistry/[resource]/[id]?edit=1', {
          resource: data.resource,
          id: data.id,
        })}>Edit record</a
      >
    {/if}
    {#if data.resource === 'products' && data.id !== 'new'}
      <a
        class="ui-button"
        data-variant="secondary"
        href={resolve(`/chemistry?view=stock&product_id=${data.id}`)}
        >View stock</a
      >
      <a
        class="ui-button"
        data-variant="secondary"
        href={resolve('/catalogue/[resource]/[id]', {
          resource: 'products',
          id: data.id,
        })}>Purchasable SKU</a
      >
    {/if}
  {/snippet}
</PageHeader>
{#if form?.error}<Notice tone="danger" announce>{form.error}</Notice>
{:else if page.url.searchParams.has('saved')}<Notice tone="success" announce
    >Saved.</Notice
  >{/if}

{#snippet documentLinks(document: Documents)}
  <div class="inline-actions">
    {#if document.sds_url}<a href={document.sds_url} rel="external noreferrer"
        >Safety data sheet</a
      >{/if}
    {#if document.technical_url}<a
        href={document.technical_url}
        rel="external noreferrer">Technical documentation</a
      >{/if}
    {#if !document.sds_url && !document.technical_url}<span class="muted"
        >No manufacturer documents recorded.</span
      >{/if}
  </div>
{/snippet}

{#snippet documentInputs(document: Documents | null)}
  <label
    >SDS URL<input
      type="url"
      name="sds_url"
      value={values('sds_url', document?.sds_url)}
    /></label
  >
  <label
    >Technical documentation URL<input
      type="url"
      name="technical_url"
      value={values('technical_url', document?.technical_url)}
    /></label
  >
{/snippet}

{#if data.resource === 'products'}
  {@const spec = data.spec}
  {@const products = data.products}
  {@const choices = data.choices}
  {@const substances = data.substances}
  {#if showEditor}
    <form class="editor" method="POST">
      <div class="form-grid">
        {#if data.id === 'new'}
          <label
            >Catalogue SKU<select
              name="product_id"
              required
              value={values('product_id')}
            >
              <option value="">Select a quantity-tracked SKU</option>
              {#each products as product (product.id)}<option value={product.id}
                  >{product.name} · {product.unit}</option
                >{/each}
            </select></label
          >
        {/if}
        <label
          >Physical form<select
            name="form"
            required
            value={values('form', spec?.form)}
          >
            <option value="">Select a form</option>
            {#each forms as value (value)}<option {value}>{words(value)}</option
              >{/each}
          </select></label
        >
        <label
          >Processing role<select
            name="role"
            required
            value={values('role', spec?.role)}
          >
            <option value="">Select a role</option>
            {#each roles as value (value)}<option {value}>{words(value)}</option
              >{/each}
          </select></label
        >
        <label
          >Substance identity<select
            name="substance_id"
            value={values('substance_id', spec?.substance_id)}
          >
            <option value="">None recorded</option>
            {#each substances as item (item.id)}<option value={item.id}
                >{item.name}</option
              >{/each}
          </select></label
        >
        <label
          >Supplied quantity<input
            type="number"
            min=".000001"
            step=".000001"
            name="supplied_quantity"
            value={values('supplied_quantity', spec?.supplied_quantity)}
          /></label
        >
        <label
          >Supplied unit<select
            name="supplied_unit"
            value={values('supplied_unit', spec?.supplied_unit)}
          >
            <option value="">Unknown or kit components</option>
            {#each measures as value (value)}<option {value}>{value}</option
              >{/each}
          </select></label
        >
        {@render documentInputs(spec)}
        <label
          >Documented storage requirements<textarea
            name="storage_requirements"
            value={values('storage_requirements', spec?.storage_requirements)}
          ></textarea></label
        >
        <label
          >Operator notes<textarea
            name="notes"
            value={values('notes', spec?.notes)}
          ></textarea></label
        >
      </div>
      <details open={Boolean(spec?.components.length || form?.error)}>
        <summary>Documented kit contents</summary>
        <p>
          Use a separate chemistry SKU for each component. Enter its supplied
          quantity per retail package in that SKU’s unit.
        </p>
        {#each Array(rowCount('component_', spec?.components.length ?? 0, extraComponents, 20)).keys() as index (index)}
          {@const item = spec?.components[index]}
          <div class="form-grid">
            <label
              >Component label<input
                name={`component_label_${index}`}
                value={values(`component_label_${index}`, item?.label)}
              /></label
            >
            <label
              >Component SKU<select
                name={`component_product_${index}`}
                value={values(`component_product_${index}`, item?.product_id)}
              >
                <option value="">Select a component</option>
                {#each choices as product (product.product_id)}<option
                    value={product.product_id}
                    >{product.product_name} · {product.purchasing_unit}</option
                  >{/each}
              </select></label
            >
            <label
              >Quantity per package<input
                type="number"
                min=".000001"
                step=".000001"
                name={`component_quantity_${index}`}
                value={values(`component_quantity_${index}`, item?.quantity)}
              /></label
            >
            <label
              >Component unit<select
                name={`component_unit_${index}`}
                value={values(`component_unit_${index}`, item?.unit)}
              >
                <option value="">Select a unit</option>
                {#each measures as value (value)}<option {value}>{value}</option
                  >{/each}
              </select></label
            >
          </div>
        {/each}
        {#if rowCount('component_', spec?.components.length ?? 0, extraComponents, 20) < 20}
          <button
            class="secondary"
            type="button"
            onclick={() => (extraComponents += 1)}>Add component row</button
          >
        {/if}
      </details>
      <details open={Boolean(spec?.ingredients.length || form?.error)}>
        <summary>Publicly documented composition</summary>
        <p>
          Enter only substances and amounts supported by the cited
          documentation.
        </p>
        {#each Array(rowCount('ingredient_', spec?.ingredients.length ?? 0, extraIngredients, 40)).keys() as index (index)}
          {@const item = spec?.ingredients[index]}
          <div class="form-grid">
            <label
              >Ingredient substance<select
                name={`ingredient_substance_${index}`}
                value={values(
                  `ingredient_substance_${index}`,
                  item?.substance_id,
                )}
              >
                <option value="">Select a substance</option>
                {#each substances as substance (substance.id)}<option
                    value={substance.id}>{substance.name}</option
                  >{/each}
              </select></label
            >
            <label
              >Published source URL<input
                type="url"
                name={`ingredient_source_${index}`}
                value={values(`ingredient_source_${index}`, item?.source_url)}
              /></label
            >
            <label
              >Reported amount as published<input
                name={`ingredient_amount_${index}`}
                value={values(
                  `ingredient_amount_${index}`,
                  item?.reported_amount,
                )}
              /></label
            >
          </div>
        {/each}
        {#if rowCount('ingredient_', spec?.ingredients.length ?? 0, extraIngredients, 40) < 40}
          <button
            class="secondary"
            type="button"
            onclick={() => (extraIngredients += 1)}>Add ingredient row</button
          >
        {/if}
      </details>
      <button type="submit">Save chemical specification</button>
    </form>
    {#if data.id === 'new'}<p>
        <a
          href={resolve('/catalogue/[resource]/[id]', {
            resource: 'products',
            id: 'new',
          })}>Create the purchasable SKU first</a
        > if it is missing.
      </p>{/if}
  {:else if spec}
    <DetailFields
      fields={[
        { label: 'Physical form', value: words(spec.form) },
        { label: 'Processing role', value: words(spec.role) },
        {
          label: 'Purchasing unit',
          value: spec.purchasing_unit,
          technical: true,
        },
        {
          label: 'Supplied quantity',
          value: spec.supplied_quantity
            ? `${decimal(spec.supplied_quantity)} ${spec.supplied_unit}`
            : null,
          technical: true,
        },
        {
          label: 'Documented storage requirements',
          value: spec.storage_requirements,
        },
        { label: 'Operator notes', value: spec.notes },
      ]}
    />
    {#if spec.substance_id}<a
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'substances',
          id: spec.substance_id,
        })}>View substance identity</a
      >{/if}
    {@render documentLinks(spec)}
    {#if spec.components.length}
      <SectionHeader title="Contents per retail package" />
      <ul class="record-list">
        {#each spec.components as item (item.label)}
          <li>
            <a
              href={resolve('/chemistry/[resource]/[id]', {
                resource: 'products',
                id: item.product_id,
              })}
              >{item.label} · {choices.find(
                (choice) => choice.product_id === item.product_id,
              )?.product_name}</a
            >
            <span class="technical">{decimal(item.quantity)} {item.unit}</span>
          </li>
        {/each}
      </ul>
    {/if}
    <SectionHeader title="Publicly documented composition" />
    {#if spec.ingredients.length}
      <ul class="record-list">
        {#each spec.ingredients as item (item.substance_id)}
          <li>
            <a
              href={resolve('/chemistry/[resource]/[id]', {
                resource: 'substances',
                id: item.substance_id,
              })}
              >{substances.find(
                (substance) => substance.id === item.substance_id,
              )?.name ?? 'Substance record'}</a
            >
            <p>
              {item.reported_amount ?? 'Amount unknown'} ·
              <a href={item.source_url} rel="external noreferrer"
                >Published source</a
              >
            </p>
          </li>
        {/each}
      </ul>
    {:else}<p class="muted">Composition unknown.</p>{/if}
  {/if}
{:else if data.resource === 'substances'}
  {@const item = data.substance}
  {#if showEditor}
    <form class="editor" method="POST">
      <div class="form-grid">
        <label
          >Substance name<input
            name="name"
            required
            value={values('name', item?.name)}
          /></label
        >
        <label
          >Formula<input
            name="formula"
            value={values('formula', item?.formula)}
          /></label
        >
        <label
          >Molar mass (g/mol)<input
            type="number"
            min=".000001"
            step=".000001"
            name="molar_mass_g_mol"
            value={values('molar_mass_g_mol', item?.molar_mass_g_mol)}
          /></label
        >
        <label
          >Purity (%)<input
            type="number"
            min=".000001"
            max="100"
            step=".000001"
            name="purity_percent"
            value={values('purity_percent', item?.purity_percent)}
          /></label
        >
        <label
          >Hydrate form<input
            name="hydrate_form"
            value={values('hydrate_form', item?.hydrate_form)}
          /></label
        >
        {@render documentInputs(item)}
        <label
          >Operator notes<textarea
            name="notes"
            value={values('notes', item?.notes)}
          ></textarea></label
        >
      </div>
      <fieldset class="ops-fieldset">
        <legend>Documented identifiers</legend>
        {#each Array(rowCount('identifier_', item?.identifiers.length ?? 0, extraIdentifiers, 40)).keys() as index (index)}
          <div class="form-grid">
            <label
              >Namespace (such as cas or ec)<input
                name={`identifier_namespace_${index}`}
                value={values(
                  `identifier_namespace_${index}`,
                  item?.identifiers[index]?.namespace,
                )}
              /></label
            >
            <label
              >Identifier value<input
                name={`identifier_value_${index}`}
                value={values(
                  `identifier_value_${index}`,
                  item?.identifiers[index]?.value,
                )}
              /></label
            >
          </div>
        {/each}
        {#if rowCount('identifier_', item?.identifiers.length ?? 0, extraIdentifiers, 40) < 40}
          <button
            type="button"
            class="secondary"
            onclick={() => (extraIdentifiers += 1)}>Add identifier</button
          >
        {/if}
      </fieldset>
      <button type="submit">Save substance</button>
    </form>
  {:else if item}
    <DetailFields
      fields={[
        { label: 'Formula', value: item.formula, technical: true },
        {
          label: 'Molar mass (g/mol)',
          value: item.molar_mass_g_mol,
          technical: true,
        },
        { label: 'Purity (%)', value: item.purity_percent, technical: true },
        { label: 'Hydrate form', value: item.hydrate_form },
        ...item.identifiers.map((identity) => ({
          label: `Identifier · ${identity.namespace.toUpperCase()} · ${identity.value}`,
          value: identity.value,
          technical: true,
        })),
        { label: 'Operator notes', value: item.notes },
      ]}
    />
    {@render documentLinks(item)}
  {/if}
{:else if data.resource === 'containers'}
  {@const item = data.container}
  {#if showEditor}
    <form class="editor" method="POST">
      <div class="form-grid">
        <label
          >Handwritten identifier<input
            name="code"
            required
            value={values('code', item?.code)}
          /></label
        >
        <label
          >Physical location<select
            name="location_id"
            required
            value={values('location_id', item?.location_id)}
          >
            <option value="">Choose a location</option>
            {#each data.locations.filter((location) => location.active || location.id === item?.location_id) as location (location.id)}
              <option value={location.id}>{locationLabel(location)}</option>
            {/each}
          </select></label
        >
        <label
          >Container material<input
            name="material"
            value={values('material', item?.material)}
          /></label
        >
        <label
          >Nominal capacity (mL)<input
            type="number"
            min=".000001"
            step=".000001"
            name="capacity_ml"
            value={values('capacity_ml', item?.capacity_ml)}
          /></label
        >
        <label
          >Known protection properties<input
            name="protection"
            value={values('protection', item?.protection)}
          /></label
        >
        <label
          >Protection documentation URL<input
            type="url"
            name="protection_source_url"
            value={values('protection_source_url', item?.protection_source_url)}
          /></label
        >
        <label
          >Status<select
            name="active"
            value={values('active', String(item?.active ?? true))}
          >
            <option value="true">Active</option><option value="false"
              >Inactive</option
            >
          </select></label
        >
        <label
          >Operator notes<textarea
            name="notes"
            value={values('notes', item?.notes)}
          ></textarea></label
        >
      </div>
      <button type="submit">Save container</button>
    </form>
  {:else if item}
    <DetailFields
      fields={[
        {
          label: 'Physical location',
          value: item.location_code,
          technical: true,
        },
        { label: 'Material', value: item.material },
        {
          label: 'Nominal capacity',
          value: item.capacity_ml ? `${decimal(item.capacity_ml)} mL` : null,
          technical: true,
        },
        { label: 'Occupancy', value: item.lot_id ? 'Assigned' : 'Unassigned' },
        { label: 'Contents', value: item.product_name },
        {
          label: 'Remaining',
          value:
            item.quantity === null
              ? null
              : `${decimal(item.quantity)} ${item.unit}`,
          technical: true,
        },
        { label: 'Known protection properties', value: item.protection },
        { label: 'Operator notes', value: item.notes },
      ]}
    />
    {#if item.protection_source_url}<a
        href={item.protection_source_url}
        rel="external noreferrer">Protection documentation</a
      >{/if}
    {#if item.lot_id}<a
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'lots',
          id: item.lot_id,
        })}>Open assigned lot</a
      >{/if}
  {/if}
{:else}
  {@const lot = data.lot}
  {#if lot.prepared_solution}
    <a
      class="ui-button"
      href={resolve('/chemistry/solutions/[id]', { id: lot.id })}
      >Open preparation and usage history</a
    >
  {/if}
  <DetailFields
    fields={[
      { label: 'Lot reference', value: lot.id, technical: true },
      {
        label: 'Manufacturer batch',
        value: lot.manufacturer_lot_code,
        technical: true,
      },
      { label: 'Acquired', value: lot.acquired_on, technical: true },
      { label: 'Opened', value: lot.opened_on, technical: true },
      { label: 'Expiration', value: lot.expiration_date, technical: true },
      { label: 'Observed condition', value: lot.condition },
      {
        label: 'Storage requirements',
        value: lot.storage_requirements ?? data.docs?.storage_requirements,
      },
      {
        label: 'Original concentration',
        value: lot.concentration_value
          ? `${decimal(lot.concentration_value)} ${lot.concentration_unit}`
          : null,
        technical: true,
      },
      { label: 'Container', value: lot.container_code },
      { label: 'Operator notes', value: lot.notes },
    ]}
  />
  <div class="inline-actions">
    <a
      href={resolve('/chemistry/[resource]/[id]', {
        resource: 'products',
        id: lot.product_id,
      })}>Chemical specification</a
    >
    <a href={resolve(`/inventory/movements?lot_id=${lot.id}`)}
      >Inventory movement history</a
    >
    {#if lot.parent_lot_id}<a
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'lots',
          id: lot.parent_lot_id,
        })}>Parent purchase lot</a
      >{/if}
    {#if lot.container_id}<a
        href={resolve('/chemistry/[resource]/[id]', {
          resource: 'containers',
          id: lot.container_id,
        })}>Container detail</a
      >{/if}
  </div>
  <SectionHeader title="Safety and technical references" />
  {@render documentLinks({
    sds_url: lot.sds_url ?? data.docs?.sds_url ?? null,
    technical_url: lot.technical_url ?? data.docs?.technical_url ?? null,
  })}
  <SectionHeader title="Remaining stock" />
  <ul class="record-list">
    {#each lot.balances as row (row.location_id)}
      <li class="inline-actions">
        <div>
          <strong>{row.location_code}</strong>
          <p class="technical">
            {decimal(row.available_quantity)}
            {row.balance_unit}
          </p>
        </div>
        {#if !lot.prepared_solution}
          <a
            class="ui-button"
            data-variant="secondary"
            href={resolve(
              `/inventory/move?lot_id=${lot.id}&source_id=${row.location_id}`,
            )}>Transfer, consume or adjust</a
          >
        {/if}
      </li>
    {:else}<li>No remaining stock.</li>{/each}
  </ul>
  {#if lot.can_unpack && lot.balances.length}
    <details
      class="catalogue-panel"
      open={form?.values?.operation === 'unpack'}
    >
      <summary>Register package contents</summary>
      <form class="editor" method="POST">
        <input type="hidden" name="operation" value="unpack" />
        <input
          type="hidden"
          name="request_id"
          value={values('request_id', data.requestId)}
        />
        <p>
          Confirm the package contents against the specification. Recording this
          operation consumes the selected packages and creates individually
          identifiable component lots.
        </p>
        <div class="form-grid">
          <label
            >Source location<select
              name="source_id"
              required
              value={values(
                'source_id',
                lot.balances.length === 1 ? lot.balances[0].location_id : '',
              )}
            >
              <option value="">Choose the package location</option>
              {#each lot.balances as row (row.location_id)}<option
                  value={row.location_id}
                  >{row.location_code} · {decimal(row.available_quantity)} packages</option
                >{/each}
            </select></label
          >
          <label
            >Whole packages to unpack<input
              type="number"
              name="package_count"
              min="1"
              max="100"
              required
              value={values('package_count')}
            /></label
          >
          <label
            >Operator notes<textarea name="notes" value={values('notes')}
            ></textarea></label
          >
        </div>
        <button type="submit">Confirm package registration</button>
      </form>
    </details>
  {/if}
  {#if lot.components.length}
    <SectionHeader title="Registered component lots" />
    <ul class="record-list">
      {#each lot.components as item (item.id)}
        <li>
          <a
            href={resolve('/chemistry/[resource]/[id]', {
              resource: 'lots',
              id: item.id,
            })}
            >{item.product_name} · {decimal(item.initial_quantity)}
            {item.unit} · {item.id.slice(0, 8)}</a
          >
        </li>
      {/each}
    </ul>
  {/if}
  {#if lot.unpack_id && !lot.unpack_reversed}
    <details
      class="catalogue-panel"
      open={form?.values?.operation === 'reverse'}
    >
      <summary>Reverse package registration</summary>
      <form class="editor" method="POST">
        <input type="hidden" name="operation" value="reverse" />
        <input
          type="hidden"
          name="request_id"
          value={values('request_id', data.requestId)}
        />
        <input type="hidden" name="unpack_id" value={lot.unpack_id} />
        <p>
          Confirm that every component is still unopened and in the original
          location.
        </p>
        <label
          >Reason<input
            name="reason"
            required
            value={values('reason')}
          /></label
        >
        <button type="submit" data-variant="destructive"
          >Confirm reversal</button
        >
      </form>
    </details>
  {/if}

  {#if !lot.unpack_reversed && !lot.prepared_solution}
    <details
      class="catalogue-panel"
      open={form?.values?.operation === 'metadata'}
    >
      <summary>Record opening, batch or container details</summary>
      <form class="editor" method="POST">
        <input type="hidden" name="operation" value="metadata" />
        <input
          type="hidden"
          name="request_id"
          value={values('request_id', data.requestId)}
        />
        <div class="form-grid">
          <label
            >Manufacturer batch code<input
              name="manufacturer_lot_code"
              value={values('manufacturer_lot_code', lot.manufacturer_lot_code)}
            /></label
          >
          <label
            >Opened on<input
              type="date"
              name="opened_on"
              value={values('opened_on', lot.opened_on)}
            /></label
          >
          <label
            >Expiration date<input
              type="date"
              name="expiration_date"
              value={values('expiration_date', lot.expiration_date)}
            /></label
          >
          <label
            >Observed condition<select
              name="condition"
              value={values('condition', lot.condition)}
            >
              {#each conditions as value (value)}<option {value}>{value}</option
                >{/each}
            </select></label
          >
          {#if lot.unit !== 'package'}
            <label
              >Stock container<select
                name="container_id"
                value={values('container_id', lot.container_id)}
              >
                <option value="">Unassigned</option>
                {#each data.containers.filter((container) => container.id === lot.container_id || (container.active && !container.lot_id && lot.balances.some((row) => row.location_id === container.location_id))) as item (item.id)}
                  <option value={item.id}
                    >{item.code} · {item.location_code}</option
                  >
                {/each}
              </select></label
            >
          {/if}
          <label
            >Original concentration<input
              type="number"
              min=".000001"
              step=".000001"
              name="concentration_value"
              value={values('concentration_value', lot.concentration_value)}
            /></label
          >
          <label
            >Concentration unit<select
              name="concentration_unit"
              value={values('concentration_unit', lot.concentration_unit)}
            >
              <option value="">Unknown</option>
              {#each concentrationUnits as value (value)}<option {value}
                  >{words(value)}</option
                >{/each}
            </select></label
          >
          <label
            >Documented storage requirements<textarea
              name="storage_requirements"
              value={values('storage_requirements', lot.storage_requirements)}
            ></textarea></label
          >
          {@render documentInputs(lot)}
          <label
            >Operator notes or correction reason<textarea
              name="notes"
              value={values('notes', lot.notes)}
            ></textarea></label
          >
        </div>
        <button type="submit">Save lot details</button>
      </form>
    </details>
  {/if}
  <SectionHeader title="Opening and condition history" />
  {#if lot.events.length}
    <Timeline
      entries={lot.events.map((event) => ({
        id: event.id,
        datetime: event.occurred_at,
        when: event.occurred_at,
        title: words(event.action),
        detail: `Opened ${event.opened_on ?? 'unknown'} · Expires ${event.expires_on ?? 'unknown'} · ${event.condition} · ${event.actor}${event.notes ? ` · ${event.notes}` : ''}`,
      }))}
    />
  {:else}<p class="muted">
      No opening or condition observations recorded.
    </p>{/if}
{/if}
