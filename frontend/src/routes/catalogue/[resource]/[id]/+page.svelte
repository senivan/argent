<script lang="ts">
  import { resolve } from '$app/paths';
  import CatalogueField from '$lib/CatalogueField.svelte';
  import {
    fieldText,
    filmFields,
    identifierChoices,
    recordTitle,
    resources,
  } from '$lib/catalogue';
  import type { Field, Identifier } from '$lib/catalogue';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const config = $derived(resources[data.resource]);
  const editing = $derived(data.record !== null);
  const showEditor = $derived(
    !editing || data.edit || (form && 'edit' in form && form.edit),
  );
  const title = $derived(
    data.record
      ? recordTitle(data.resource, data.record, data.choices)
      : `New ${config.singular}`,
  );
  const film = $derived(
    data.record?.film as Record<string, unknown> | null | undefined,
  );
  const identifiers = $derived(
    (data.record?.identifiers as Identifier[] | undefined) ?? [],
  );
  const pendingBarcode = $derived(form?.values?.barcode || data.barcode);
  let kind = $derived(form?.values?.kind ?? 'ean_13');

  function fieldValue(field: Field, nested = false) {
    const key = nested ? `film.${field.name}` : field.name;
    return String(
      form?.values?.[key] ??
        (nested ? film?.[field.name] : data.record?.[field.name]) ??
        (key === 'name' ? data.suggestedName : null) ??
        (key === 'manufacturer_id' ? data.suggestedManufacturer : null) ??
        (editing ? '' : (field.initial ?? '')),
    );
  }

  const notices: Record<string, string> = {
    saved: 'Record saved.',
    associated: 'Identifier associated.',
    removed: 'Identifier removed.',
  };
</script>

<svelte:head><title>{title} | Argent</title></svelte:head>

<a
  class="back-link"
  href={resolve('/catalogue/[resource]', { resource: data.resource })}
  >Back to {config.label.toLowerCase()}</a
>
<PageHeader {title}>
  {#snippet actions()}
    {#if editing && !showEditor}
      <a
        class="ui-button"
        href={resolve('/catalogue/[resource]/[id]?edit=true', {
          resource: data.resource,
          id: data.id,
        })}>Edit {config.singular}</a
      >
    {/if}
  {/snippet}
</PageHeader>
{#if form?.error}
  <Notice tone="danger" announce>{form.error}</Notice>
{:else if data.notice && notices[data.notice]}
  <Notice tone="success" announce>{notices[data.notice]}</Notice>
{/if}

{#if pendingBarcode && editing}
  <form method="POST" action="?/identify" class="catalogue-panel association">
    <p>
      Associate barcode <strong>{pendingBarcode}</strong> with this product.
    </p>
    <input type="hidden" name="barcode" value={pendingBarcode} />
    <button type="submit">Associate barcode</button>
  </form>
{/if}

{#if showEditor}
  <form class="catalogue-panel editor" method="POST" action="?/save">
    {#if pendingBarcode && !editing}
      <p class="notice">
        Barcode <strong>{pendingBarcode}</strong> will be associated when the product
        is saved.
      </p>
      <input type="hidden" name="barcode" value={pendingBarcode} />
    {/if}
    <div class="form-grid">
      {#each config.fields as field (field.name)}
        <CatalogueField
          {field}
          references={data.choices}
          value={fieldValue(field)}
          readOnly={editing &&
            'readOnlyOnEdit' in field &&
            field.readOnlyOnEdit === true}
        />
      {/each}
    </div>
    {#if data.resource === 'products'}
      <details open={!!film || !!form?.values?.['film.film_stock_id']}>
        <summary>Film packaging</summary>
        <p>
          Choose a film stock and enter the format and package count for film
          products.
        </p>
        <div class="form-grid">
          {#each filmFields as field (field.name)}
            <CatalogueField
              {field}
              references={data.choices}
              value={fieldValue(field, true)}
              name={`film.${field.name}`}
            />
          {/each}
        </div>
      </details>
    {/if}
    <div class="inline-actions">
      <button type="submit"
        >{editing ? 'Save changes' : `Create ${config.singular}`}</button
      >
      {#if editing}
        <a
          class="ui-button"
          data-variant="secondary"
          href={resolve('/catalogue/[resource]/[id]', {
            resource: data.resource,
            id: data.id,
          })}>Discard changes</a
        >
      {/if}
    </div>
  </form>
{:else if data.record}
  {@const record = data.record}
  <section class="catalogue-panel">
    <SectionHeader title="Record details" />
    <DetailFields
      fields={config.fields.map((field) => ({
        label: field.label,
        value: fieldText(field, record[field.name], data.choices),
        technical: field.type === 'number',
      }))}
    />
  </section>
  {#if data.resource === 'products' && film}
    <section class="catalogue-panel">
      <SectionHeader title="Film packaging" />
      <DetailFields
        fields={filmFields.map((field) => ({
          label: field.label,
          value: fieldText(field, film?.[field.name], data.choices),
          technical: field.type === 'number',
        }))}
      />
    </section>
  {/if}
{/if}

{#if data.resource === 'products' && editing}
  <section class="catalogue-panel editor">
    <div class="catalogue-heading">
      <h2>Identifiers</h2>
      <a href={resolve('/catalogue/scan')}>Scan barcode</a>
    </div>
    {#if identifiers.length}
      <ul class="record-list identifier-list">
        {#each identifiers as identifier (identifier.id)}
          <li>
            <div>
              <strong>{identifier.value}</strong>
              <span class="record-meta">
                {identifierChoices.find(
                  (choice) => choice.value === identifier.kind,
                )?.label}
                {#if identifier.is_primary}
                  · Primary{/if}
                {#if identifier.kind === 'retailer_sku'}
                  · {data.choices.suppliers?.find(
                    (supplier) =>
                      `supplier:${supplier.value}` === identifier.namespace,
                  )?.label}
                {:else if identifier.kind === 'internal'}
                  · {identifier.namespace.slice('internal:'.length)}
                {/if}
              </span>
            </div>
            {#if !identifier.is_primary}
              <details>
                <summary>Remove identifier</summary>
                <form method="POST" action="?/removeIdentifier">
                  <p>Remove {identifier.value} from this product?</p>
                  <input
                    type="hidden"
                    name="identifier_id"
                    value={identifier.id}
                  />
                  <button
                    type="submit"
                    data-variant="destructive"
                    aria-label={`Confirm removal of identifier ${identifier.value}`}
                    >Remove</button
                  >
                </form>
              </details>
            {/if}
          </li>
        {/each}
      </ul>
    {:else}
      <p>No identifiers have been associated.</p>
    {/if}
    <form method="POST" action="?/identify" class="form-grid">
      <label>
        <span>Identifier type</span>
        <select name="kind" bind:value={kind}>
          {#each identifierChoices as choice (choice.value)}
            <option value={choice.value}>{choice.label}</option>
          {/each}
        </select>
      </label>
      <label>
        <span>Identifier value</span>
        <input
          name="value"
          value={form?.values?.value ?? ''}
          required
          maxlength="120"
        />
      </label>
      {#if kind === 'retailer_sku'}
        <CatalogueField
          field={{
            name: 'supplier_id',
            label: 'Supplier',
            reference: 'suppliers',
            required: true,
          }}
          references={data.choices}
          value={form?.values?.supplier_id}
        />
      {:else if kind === 'internal'}
        <CatalogueField
          field={{
            name: 'namespace',
            label: 'Internal namespace',
            hint: 'Defaults to argent.',
          }}
          references={data.choices}
          value={form?.values?.namespace}
        />
      {/if}
      <div><button type="submit">Add identifier</button></div>
    </form>
  </section>
  <a
    href={resolve(
      `/catalogue/[resource]?${new URLSearchParams({ product_id: data.id })}`,
      { resource: 'supplier-products' },
    )}>View supplier listings</a
  >
{/if}
