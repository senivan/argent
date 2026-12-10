<script lang="ts">
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
  let previewFailures = $state<string[]>([]);
  const roles = [
    'acquisition_original',
    'negative_master',
    'positive_master',
    'calibration_capture',
    'artistic_interpretation',
  ];
</script>

<svelte:head><title>Frame {data.frame.position} | Argent</title></svelte:head>
<PageHeader title={'Frame ' + data.frame.position} />
<a href={resolve('/film/[id]', { id: data.frame.roll_id })}
  >Roll laboratory provenance</a
>
<p>
  {data.frame.format ?? 'Format unknown'} · {data.frame.orientation ??
    'Orientation unknown'}
</p>
<p>{data.frame.notes ?? ''}</p>
{#if data.frame.exposure}<pre>{JSON.stringify(
      data.frame.exposure,
      null,
      2,
    )}</pre>{/if}
{#if form?.error}<Notice tone="danger">{form.error}</Notice>{/if}
{#if form?.success}<Notice tone="success">Media record saved.</Notice>{/if}
<details>
  <summary>Associate an existing Immich asset</summary>
  <form method="POST" action="?/associate">
    <input type="hidden" name="request_id" value={data.requestId} />
    <label>Immich asset UUID<input name="asset_id" required /></label>
    <label
      >Asset role<select name="role"
        >{#each roles as role (role)}<option>{role}</option>{/each}</select
      ></label
    >
    <button>Verify and associate asset</button>
  </form>
</details>
<details>
  <summary>Ingest an original into Immich</summary>
  <form method="POST" action="?/upload" enctype="multipart/form-data">
    <input type="hidden" name="request_id" value={data.requestId} />
    <label>Original file<input type="file" name="file" required /></label>
    <label
      >Reported file creation time<input
        type="datetime-local"
        name="created_at"
        required
      /></label
    >
    <label
      >Reported file modification time<input
        type="datetime-local"
        name="modified_at"
        required
      /></label
    >
    <label
      >Asset role<select name="role"
        >{#each roles as role (role)}<option>{role}</option>{/each}</select
      ></label
    >
    <p>
      The temporary original is retained until Immich checksum verification
      succeeds.
    </p>
    <button>Upload and verify original</button>
  </form>
</details>
<SectionHeader title="Assets and ingestion provenance" />
<ul class="record-list">
  {#each data.frame.assets as asset (asset.id)}<li>
      <strong>{asset.original_filename}</strong>
      <p>
        {asset.role} · {asset.state}
        {asset.detached_at ? '· Detached' : ''}
      </p>
      {#if asset.state === 'verified' && !asset.detached_at && !asset.details.reconciled_to && !previewFailures.includes(asset.id)}<img
          src={resolve('/photography/preview/[id]', { id: asset.id }) +
            '?size=preview'}
          alt={'Immich photograph associated with frame ' + data.frame.position}
          loading="lazy"
          onerror={() => (previewFailures = [...previewFailures, asset.id])}
        />{/if}
      <p class="technical">
        {asset.immich_asset_id ??
          (asset.details.reconciled_to
            ? 'Reconciled to an existing association'
            : 'Remote asset pending')} · SHA-1 {asset.checksum ?? 'Unknown'}
      </p>
      {#if previewFailures.includes(asset.id)}<Notice tone="warning"
          >Authorised preview unavailable. Check the Immich connection and asset
          access.</Notice
        >{/if}
      <p>
        {asset.file_format ?? 'File format unknown'} · Ingested {asset.ingested_at}
      </p>
      <details>
        <summary>Asset metadata</summary>
        <pre>{JSON.stringify(asset.details, null, 2)}</pre>
      </details>
      {#if asset.error}<Notice tone="danger">{asset.error}</Notice>{/if}
      {#if asset.state === 'failed' || asset.state === 'uploaded'}<form
          method="POST"
          action="?/retry"
        >
          <input type="hidden" name="id" value={asset.id} /><button
            >Retry retained ingestion</button
          >
        </form>{/if}
      {#if !asset.detached_at}<form method="POST" action="?/detach">
          <input type="hidden" name="id" value={asset.id} /><button
            data-variant="secondary">Detach Argent association</button
          >
        </form>{/if}
    </li>{:else}<li>No digital assets associated.</li>{/each}
</ul>

<style>
  img {
    max-width: 100%;
    height: auto;
    display: block;
    border: 0;
    border-radius: 0;
  }
  pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
  }
  .technical {
    overflow-wrap: anywhere;
  }
</style>
