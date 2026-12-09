<script lang="ts">
  import { resolve } from '$app/paths';
  import { Barcode, ClipboardList, PackageOpen } from '@lucide/svelte';
  import { orderStatus } from '$lib/operations';
  import DetailFields from '$lib/ui/DetailFields.svelte';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import StateView from '$lib/ui/StateView.svelte';
  import StatusMark from '$lib/ui/StatusMark.svelte';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
</script>

<svelte:head><title>Overview | Argent</title></svelte:head>

<div class="page-stack">
  <PageHeader title="Laboratory overview">
    {#snippet actions()}
      <a
        class="ui-button"
        data-variant="secondary"
        href={resolve('/catalogue/scan')}
        ><Barcode size={16} aria-hidden="true" /> Scan barcode</a
      >
    {/snippet}
  </PageHeader>

  <div class="overview-columns">
    <section class="overview-section">
      <SectionHeader title="Incoming deliveries">
        {#snippet actions()}<a href={resolve('/procurement')}>View orders</a
          >{/snippet}
      </SectionHeader>
      {#if data.incoming === null}
        <StateView
          kind="offline"
          title="Purchase orders unavailable"
          description="Refresh the overview to try again."
        />
      {:else if data.incoming.items.length === 0}
        <StateView
          kind="empty"
          title="No open deliveries"
          description="Placed orders with outstanding items will appear here."
        />
      {:else}
        <DetailFields
          fields={[
            {
              label: 'Ordered',
              value: String(data.incoming.ordered),
              technical: true,
            },
            {
              label: 'Partially received',
              value: String(data.incoming.partial),
              technical: true,
            },
          ]}
        />
        <ul class="record-list">
          {#each data.incoming.items as order (order.id)}
            <li>
              <a
                class="technical"
                href={resolve('/procurement/[id]', { id: order.id })}
                >{order.reference}</a
              >
              <div class="record-meta">
                <span>{order.supplier_name}</span>
                <StatusMark
                  label={orderStatus[order.status]}
                  tone={order.status === 'ordered' ? 'info' : 'warning'}
                />
                {#if order.expected_delivery_date}<span
                    >Expected <time
                      class="technical"
                      datetime={order.expected_delivery_date}
                      >{order.expected_delivery_date}</time
                    ></span
                  >{/if}
              </div>
            </li>
          {/each}
        </ul>
      {/if}
      <div class="inline-actions">
        <a class="ui-button" href={resolve('/procurement/new')}
          ><ClipboardList size={16} aria-hidden="true" /> New purchase order</a
        >
      </div>
    </section>

    <section class="overview-section">
      <SectionHeader title="Stock">
        {#snippet actions()}<a href={resolve('/inventory')}>View stock</a
          >{/snippet}
      </SectionHeader>
      {#if data.balances === null}
        <StateView
          kind="offline"
          title="Stock unavailable"
          description="Refresh the overview to try again."
        />
      {:else if data.balances === 0}
        <StateView
          kind="empty"
          title="No stock balances"
          description="Receive an order or register materials already on hand."
        />
      {:else}
        <DetailFields
          fields={[
            {
              label: 'Lot-location balances',
              value: String(data.balances),
              technical: true,
            },
          ]}
        />
      {/if}
      <div class="inline-actions">
        <a
          class="ui-button"
          data-variant="secondary"
          href={resolve('/inventory/register')}
          ><PackageOpen size={16} aria-hidden="true" /> Register existing stock</a
        >
      </div>
    </section>
  </div>

  <section class="catalogue-panel">
    <SectionHeader title="Film laboratory" />
    <dl class="detail-fields">
      <div>
        <dt><a href={resolve('/film?view=queue')}>Exposed-film queue</a></dt>
        <dd class="technical">{data.film.queued ?? 'Unavailable'}</dd>
      </div>
      <div>
        <dt>
          <a href={resolve('/film/lab/[section]', { section: 'cameras' })}
            >Cameras loaded</a
          >
        </dt>
        <dd class="technical">{data.film.loaded ?? 'Unavailable'}</dd>
      </div>
      <div>
        <dt>
          <a href={resolve('/film?available=true')}>Unexposed rolls available</a
          >
        </dt>
        <dd class="technical">{data.film.available ?? 'Unavailable'}</dd>
      </div>
    </dl>
  </section>

  <section class="catalogue-panel">
    <SectionHeader title="Service health">
      {#snippet actions()}<a href={resolve('/')} data-sveltekit-reload
          >Refresh overview</a
        >{/snippet}
    </SectionHeader>
    <div class="inline-actions">
      <span>Backend API</span>
      <StatusMark
        label={data.backendHealthy ? 'Online' : 'Unavailable'}
        tone={data.backendHealthy ? 'success' : 'danger'}
      />
    </div>
  </section>
</div>
