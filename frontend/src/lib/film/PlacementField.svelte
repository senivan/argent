<script lang="ts">
  import type { Container } from '$lib/film/types';
  import { locationLabel, type Location } from '$lib/operations';
  import SlotSelector from '$lib/ui/SlotSelector.svelte';

  let {
    containers,
    locations,
    initial,
    grid = true,
  }: {
    containers: Container[];
    locations: Location[];
    initial?: Record<string, string>;
    grid?: boolean;
  } = $props();
  let location = $derived(initial?.location_id ?? '');
  let container = $derived(initial?.container_id ?? '');
  const slots = $derived(
    containers
      .filter((item) => item.kind === 'tray_position')
      .map((item) => ({
        code: item.code,
        state: (item.occupants.length ? 'Occupied' : 'Available') as
          'Occupied' | 'Available',
        reference: item.occupants[0]?.code,
      })),
  );
  let slot = $derived(
    containers.find((item) => item.id === container)?.code ?? '',
  );
</script>

<fieldset class="ops-fieldset">
  <legend>Physical destination</legend>
  <div class="form-grid">
    <label
      >Numbered container
      <select
        name="container_id"
        bind:value={container}
        onchange={() => {
          if (container) location = '';
        }}
      >
        <option value="">Choose a container or use a direct location</option>
        {#each containers as item (item.id)}
          <option value={item.id}
            >{item.code} · {locations.find(
              (entry) => entry.id === item.location_id,
            )?.code ?? 'Location unknown'}</option
          >
        {/each}
      </select>
    </label>
    <label
      >Direct location
      <select
        name="location_id"
        bind:value={location}
        onchange={() => {
          if (location) container = '';
        }}
      >
        <option value="">Select a location</option>
        {#each locations as item (item.id)}<option value={item.id}
            >{locationLabel(item)}</option
          >{/each}
      </select>
    </label>
  </div>
  {#if grid && slots.length}
    <details>
      <summary>Choose from numbered tray positions</summary>
      <SlotSelector
        {slots}
        bind:value={
          () => slot,
          (value) => {
            container =
              containers.find((item) => item.code === value)?.id ?? '';
            if (container) location = '';
          }
        }
      />
    </details>
  {/if}
</fieldset>
