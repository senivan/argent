<script lang="ts">
  import { Search } from '@lucide/svelte';
  import type { PageProps } from './$types';
  import BulkActions from '$lib/ui/BulkActions.svelte';
  import Button from '$lib/ui/Button.svelte';
  import DataTable from '$lib/ui/DataTable.svelte';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import Field from '$lib/ui/Field.svelte';
  import Measurement from '$lib/ui/Measurement.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import Overlay from '$lib/ui/Overlay.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Pagination from '$lib/ui/Pagination.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import SlotSelector from '$lib/ui/SlotSelector.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import Timeline from '$lib/ui/Timeline.svelte';

  let { data }: PageProps = $props();
  let dialog = $state(false);
  let drawer = $state(false);
  let search = $state('');
  let pageOffset = $state(0);
  let selected = $state<string[]>([]);
  let slot = $state('');
  let notice = $state('');
  const matches = $derived(
    data.records.filter((record) =>
      [record.id, record.name, record.location].some((text) =>
        text.toLowerCase().includes(search.trim().toLowerCase()),
      ),
    ),
  );
  const rows = $derived(matches.slice(pageOffset, pageOffset + 2));
  const columns = [
    { key: 'reference', label: 'Reference' },
    { key: 'location', label: 'Location' },
    { key: 'status', label: 'Status' },
    { key: 'quantity', label: 'Quantity', numeric: true },
  ];

  function clearSelection() {
    selected = [];
    notice = 'Selection cleared.';
  }
</script>

<svelte:head><title>Component showcase | Argent</title></svelte:head>

<div class="page-stack">
  <PageHeader
    title="Component showcase"
    description="Synthetic examples for development. No laboratory records are written."
  >
    {#snippet actions()}
      <Button variant="secondary" onclick={() => (drawer = true)}
        >Open drawer</Button
      >
      <Button onclick={() => (dialog = true)}>Open dialog</Button>
    {/snippet}
  </PageHeader>

  <section class="showcase-section">
    <SectionHeader title="Stock records" />
    <div class="filters">
      <Field label="Search records">
        {#snippet control(attributes)}
          <input
            {...attributes}
            type="search"
            bind:value={search}
            oninput={() => (pageOffset = 0)}
          />
        {/snippet}
      </Field>
    </div>
    {#if selected.length}
      <BulkActions selected={selected.length}>
        <Button variant="quiet" onclick={clearSelection}>Clear selection</Button
        >
      </BulkActions>
    {/if}
    {#if notice}<Notice tone="success" announce>{notice}</Notice>{/if}

    {#snippet reference(row: (typeof rows)[number])}
      <div class="entity-reference">
        <a href="#example-record" class="technical"
          >{row.id}<span class="visually-hidden"> — {row.name}</span></a
        >
        <div>{row.name}</div>
      </div>
    {/snippet}
    {#snippet selectRecord(row: (typeof rows)[number])}
      <label
        ><input type="checkbox" bind:group={selected} value={row.id} /> Select
        <span class="technical">{row.id}</span></label
      >
    {/snippet}
    {#if rows.length}
      <DataTable
        label="Example stock records"
        {rows}
        {columns}
        rowKey={(row) => row.id}
      >
        {#snippet cell(row, key)}
          {#if key === 'reference'}
            <div class="inline-actions">
              {@render selectRecord(row)}{@render reference(row)}
            </div>
          {:else if key === 'status'}
            <StatusMark
              label={row.status}
              tone={row.status === 'Available' ? 'success' : 'warning'}
            />
          {:else if key === 'location'}
            <span class="technical">{row.location}</span>
          {:else if key === 'quantity'}
            {row.quantity ?? 'Unknown'}
          {/if}
        {/snippet}
        {#snippet record(row)}
          {@render reference(row)}
          <div class="record-meta">
            <StatusMark
              label={row.status}
              tone={row.status === 'Available' ? 'success' : 'warning'}
            /><span class="technical">{row.location}</span><span
              >{row.quantity === null
                ? 'Quantity unknown'
                : `${row.quantity} units`}</span
            >
          </div>
          {@render selectRecord(row)}
        {/snippet}
      </DataTable>
      <Pagination total={matches.length} offset={pageOffset} limit={2}>
        {#snippet previous()}<Button
            variant="quiet"
            onclick={() => (pageOffset -= 2)}>Previous</Button
          >{/snippet}
        {#snippet next()}<Button
            variant="quiet"
            onclick={() => (pageOffset += 2)}>Next</Button
          >{/snippet}
      </Pagination>
    {:else}
      <StateView
        kind="empty"
        title="No matching records"
        description="Try a different reference or location."
      />
    {/if}
  </section>

  <div class="showcase-columns">
    <section class="showcase-section" id="example-record">
      <SectionHeader
        title="Record EX-001"
        description="Film pack · Example catalogue record"
      />
      <DetailFields
        fields={[
          { label: 'Reference', value: 'EX-001', technical: true },
          { label: 'Location', value: 'TRAY-A / 01', technical: true },
          { label: 'Manufacturer', value: null },
          {
            label: 'Lot',
            value:
              'EXAMPLE-LOT-UNBROKEN-IDENTIFIER-0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ',
            technical: true,
          },
        ]}
      />
      <h3>History</h3>
      <Timeline
        entries={[
          {
            id: 'registered',
            title: 'Example pack registered',
            when: '03 Jun 2025 · 09:15 UTC',
            datetime: '2025-06-03T09:15:00Z',
          },
          {
            id: 'moved',
            title: 'Moved to tray A',
            when: '03 Jun 2025 · 09:32 UTC',
            datetime: '2025-06-03T09:32:00Z',
          },
        ]}
      />
    </section>

    <section class="showcase-section">
      <SectionHeader title="Storage and measurements" />
      <SlotSelector slots={[...data.slots]} bind:value={slot} />
      <p class="muted" role="status">
        {slot ? `Selected ${slot}` : 'No slot selected'}
      </p>
      <div class="detail-fields">
        <div>
          <h3>Temperature</h3>
          <Measurement value="20.1" unit="°C" state="Historical" large />
        </div>
        <div>
          <h3>Humidity</h3>
          <Measurement value={null} unit="% RH" state="Measured" />
        </div>
      </div>
    </section>

    <section class="showcase-section">
      <SectionHeader title="Form controls" />
      <div class="form-grid">
        <Field
          label="Reference"
          required
          hint="Use an example reference."
          error="Enter at least 4 characters."
        >
          {#snippet control(attributes)}<input
              {...attributes}
              value="EX"
            />{/snippet}
        </Field>
        <Field label="Location" hint="Type a code to find a storage location.">
          {#snippet control(attributes)}
            <input {...attributes} list="example-locations" />
            <datalist id="example-locations"
              ><option value="TRAY-A"></option><option value="CABINET-01"
              ></option></datalist
            >
          {/snippet}
        </Field>
        <Field label="Category">
          {#snippet control(attributes)}
            <select {...attributes}
              ><option>Film</option><option>Archival supplies</option></select
            >
          {/snippet}
        </Field>
        <Field label="Received on">
          {#snippet control(attributes)}<input
              {...attributes}
              type="date"
            />{/snippet}
        </Field>
        <Field label="Quantity">
          {#snippet control(attributes)}<input
              {...attributes}
              class="technical"
              type="number"
              value="5"
              min="1"
            />{/snippet}
        </Field>
        <label><input type="checkbox" /> Include inactive records</label>
      </div>
      <div class="inline-actions">
        <Button onclick={() => (dialog = true)}>Review</Button>
        <Button variant="secondary" onclick={() => (drawer = true)}
          >More details</Button
        >
        <Button
          variant="quiet"
          icon
          aria-label="Focus record search"
          onclick={() =>
            document
              .querySelector<HTMLInputElement>('input[type=search]')
              ?.focus()}><Search size={16} /></Button
        >
        <Button disabled>Unavailable</Button>
      </div>
    </section>

    <section class="showcase-section">
      <SectionHeader title="Status and feedback" />
      <div class="inline-actions">
        <StatusMark tone="neutral" label="Draft" /><StatusMark
          tone="success"
          label="Received"
        /><StatusMark tone="warning" label="Partial" /><StatusMark
          tone="danger"
          label="Cancelled"
        /><StatusMark tone="info" label="Ordered" />
      </div>
      <Notice>Reporting an example issue does not change stock.</Notice>
      <StateView kind="loading" title="Loading records" />
      <StateView kind="empty" title="No records yet" />
      <StateView kind="error" title="Request failed" />
      <StateView kind="denied" title="Access denied" />
      <StateView
        kind="offline"
        title="Connection unavailable"
        description="Reconnect before retrying this operation."
      />
    </section>
  </div>
</div>

<Overlay
  title="Clear example selection"
  description="This action clears the selected fixture rows."
  bind:open={dialog}
>
  <Button
    variant="destructive"
    onclick={() => {
      clearSelection();
      dialog = false;
    }}>Clear selection</Button
  >
</Overlay>
<Overlay
  title="Example stock details"
  description="Synthetic fixture used to demonstrate the responsive drawer."
  drawer
  bind:open={drawer}
>
  <DetailFields
    fields={[
      { label: 'Reference', value: 'EX-001', technical: true },
      { label: 'Category', value: 'Photographic film' },
    ]}
  />
</Overlay>
