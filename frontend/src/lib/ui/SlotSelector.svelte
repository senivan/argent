<script lang="ts">
  import StatusMark from './StatusMark.svelte';
  let {
    slots,
    value = $bindable(''),
    readonly = false,
  }: {
    slots: Array<{
      code: string;
      state: 'Available' | 'Occupied' | 'Unavailable';
      reference?: string;
    }>;
    value?: string;
    readonly?: boolean;
  } = $props();
  let listView = $state(false);
  const name = $props.id();
</script>

<fieldset class="ops-fieldset">
  <legend>Storage slots</legend>
  <label class="slot-view-choice"
    ><input type="checkbox" bind:checked={listView} /> List view</label
  >
  <div class={listView ? 'slot-list' : 'slot-grid'}>
    {#each slots as slot (slot.code)}
      <label>
        <input
          type="radio"
          {name}
          value={slot.code}
          bind:group={value}
          disabled={readonly || slot.state !== 'Available'}
        />
        <span
          ><span class="technical">{slot.code}</span><br />
          <StatusMark
            label={slot.state}
            tone={slot.state === 'Available'
              ? 'success'
              : slot.state === 'Occupied'
                ? 'info'
                : 'neutral'}
          />
          {#if slot.reference}<span class="technical">
              · {slot.reference}</span
            >{/if}
        </span>
      </label>
    {/each}
  </div>
</fieldset>
