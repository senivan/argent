<script lang="ts">
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
</script>

<svelte:head><title>Roll contact sheet | Argent</title></svelte:head>
<PageHeader title="Roll contact sheet" />
<a href={resolve('/photography/integration')}
  >Immich connection and diagnostics</a
>
{#if form?.error}<Notice tone="danger">{form.error}</Notice>{/if}
<form method="GET">
  <label
    >Film roll<select name="roll"
      ><option value="">Select roll</option
      >{#each data.rolls as roll (roll.id)}<option
          value={roll.id}
          selected={roll.id === data.rollId}>{roll.code}</option
        >{/each}</select
    ></label
  ><button>Open contact sheet</button>
</form>
{#if data.rollId}
  <details>
    <summary>Register a physical frame</summary>
    <form method="POST" class="editor">
      <input
        type="hidden"
        name="request_id"
        value={form?.values?.request_id ?? data.requestId}
      /><input type="hidden" name="roll_id" value={data.rollId} />
      <label
        >Frame number or physical position<input
          name="position"
          required
          value={form?.values?.position ?? ''}
        /></label
      >
      <label
        >Format<input name="format" value={form?.values?.format ?? ''} /></label
      >
      <label
        >Orientation<select name="orientation"
          ><option value="">Unknown</option
          >{#each ['portrait', 'landscape', 'square', 'other'] as value (value)}<option
              >{value}</option
            >{/each}</select
        ></label
      >
      <label
        >Exposure index, if known<input
          type="number"
          name="exposure_index"
          min="1"
        /></label
      >
      <label
        >Project<select name="project_id"
          ><option value="">Unknown</option
          >{#each data.projects as project (project.id)}<option
              value={project.id}>{project.name}</option
            >{/each}</select
        ></label
      >
      <label
        >Physical negative location<select name="negative_id"
          ><option value="">Unknown or not archived</option
          >{#each data.archive as position (position.id)}<option
              value={position.id}
              >{position.binder_code} · sleeve {position.position}</option
            >{/each}</select
        ></label
      >
      <label
        >Notes<textarea name="notes">{form?.values?.notes ?? ''}</textarea
        ></label
      ><button>Create frame</button>
    </form>
  </details>
  <ul class="contact-sheet">
    {#each data.frames.items as frame (frame.id)}<li>
        <a href={resolve('/photography/frames/[id]', { id: frame.id })}
          >{#if frame.thumbnail_asset_id}<img
              src={resolve('/photography/preview/[id]', {
                id: frame.thumbnail_asset_id,
              })}
              alt={'Frame ' + frame.position}
              loading="lazy"
            />{/if}Frame {frame.position}</a
        >
        · {frame.format ?? 'Format unknown'}
      </li>{:else}<li>No physical frames registered.</li>{/each}
  </ul>
  <nav aria-label="Contact sheet pages">
    {#if data.offset > 0}<a
        href={resolve(
          `/photography?roll=${data.rollId}&offset=${Math.max(0, data.offset - 100)}`,
        )}>Previous frames</a
      >{/if}
    {#if data.offset + 100 < data.frames.total}<a
        href={resolve(
          `/photography?roll=${data.rollId}&offset=${data.offset + 100}`,
        )}>Next frames</a
      >{/if}
  </nav>
{/if}

<style>
  .contact-sheet {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(160px, 1fr));
    gap: var(--space-4, 16px);
    list-style: none;
    padding: 0;
  }
  .contact-sheet li {
    min-width: 0;
  }
  .contact-sheet img {
    display: block;
    width: 100%;
    height: auto;
    border: 0;
    border-radius: 0;
    margin-bottom: 8px;
  }
</style>
