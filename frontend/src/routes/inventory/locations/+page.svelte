<script lang="ts">
  import { resolve } from '$app/paths';
  import { SvelteMap } from 'svelte/reactivity';
  import { locationLabel } from '$lib/operations';
  import type { Location } from '$lib/operations';
  import type { PageProps } from './$types';

  let { data, form }: PageProps = $props();
  const selected = $derived(data.selected);
  const value = (key: keyof Location, fallback = '') =>
    form?.values?.[key] ?? String(selected?.[key] ?? fallback);
  const children = $derived.by(() => {
    const grouped = new SvelteMap<string | null, Location[]>();
    for (const place of data.locations) {
      const siblings = grouped.get(place.parent_id) ?? [];
      siblings.push(place);
      grouped.set(place.parent_id, siblings);
    }
    return grouped;
  });
</script>

<svelte:head><title>Storage locations | Argent</title></svelte:head>
<h1>Storage locations</h1>
{#snippet branch(parent: string | null)}
  {@const locations = children.get(parent) ?? []}
  {#if locations.length}
    <ul class="ops-tree">
      {#each locations as place (place.id)}
        <li>
          <a
            href={resolve(
              `/inventory/locations?edit=${place.id}#location-form`,
            )}>{locationLabel(place)}</a
          >
          <small>{place.location_type}{place.active ? '' : ' · Inactive'}</small
          >
          {@render branch(place.id)}
        </li>
      {/each}
    </ul>
  {/if}
{/snippet}
{#if data.locations.length}
  <section class="catalogue-panel">{@render branch(null)}</section>
{:else}<p class="catalogue-panel">No storage locations yet.</p>{/if}
<section class="catalogue-panel editor" id="location-form">
  <div class="catalogue-heading">
    <h2>{selected ? 'Edit storage location' : 'New storage location'}</h2>
    {#if selected}<a href={resolve('/inventory/locations#location-form')}
        >Add a location</a
      >{/if}
  </div>
  {#if form?.error}<p class="notice error-notice" role="alert">
      {form.error}
    </p>{/if}
  <form method="POST" class="editor">
    <input type="hidden" name="id" value={value('id')} />
    <div class="form-grid">
      <label
        ><span>Code</span><input
          name="code"
          value={value('code')}
          placeholder="e.g. LAB-FRIDGE"
          required
        /></label
      >
      <label
        ><span>Name</span><input
          name="name"
          value={value('name')}
          required
        /></label
      >
      <label
        ><span>Location type</span><input
          name="location_type"
          value={value('location_type')}
          placeholder="e.g. refrigerator"
          required
        /></label
      >
      <label
        ><span>Parent location</span><select
          name="parent_id"
          value={value('parent_id')}
        >
          <option value="">Top-level location</option>
          {#each data.locations.filter((place) => place.id !== selected?.id) as place (place.id)}<option
              value={place.id}>{locationLabel(place)}</option
            >{/each}
        </select></label
      >
      <label
        ><span>Status</span><select
          name="active"
          value={value('active', 'true')}
        >
          <option value="true">Active</option><option value="false"
            >Inactive</option
          >
        </select></label
      >
      <label
        ><span>Notes</span><textarea
          name="notes"
          value={value('notes')}
          rows="2"
        ></textarea></label
      >
    </div>
    <button type="submit">Save location</button>
  </form>
</section>
