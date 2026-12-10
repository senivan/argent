<script lang="ts">
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
  let selectedRecipe = $state('');
</script>

<svelte:head><title>Development batches | Argent</title></svelte:head>
<PageHeader
  title="Development batches"
  description="Plan processing from the exposed-film queue and retain actual execution history."
/>
{#if form?.error}<Notice tone="danger">{form.error}</Notice>{/if}
<details>
  <summary>Plan a batch</summary>
  <form method="POST" class="editor">
    <input
      type="hidden"
      name="request_id"
      value={form?.values?.request_id ?? data.requestId}
    />
    <label
      >Operator<input
        name="operator"
        required
        value={form?.values?.operator ?? ''}
      /></label
    >
    <label
      >Published recipe<select
        name="recipe"
        required
        bind:value={selectedRecipe}
        ><option value="">Select recipe</option
        >{#each data.versions as v (v.id)}<option value={v.id}
            >{v.content.name} · revision {v.revision}</option
          >{/each}</select
      ></label
    >
    <fieldset>
      <legend>Exposed rolls</legend>{#each data.rolls as roll (roll.id)}<label
          ><input
            type="checkbox"
            name="roll"
            value={roll.id}
          />{roll.code}</label
        >{:else}<p>No rolls in the development queue.</p>{/each}
    </fieldset>
    <label
      >Development tank<select name="tank" required
        ><option value="">Select equipment</option
        >{#each data.equipment as item (item.id)}<option value={item.id}
            >{item.code}</option
          >{/each}</select
      ></label
    >
    <details>
      <summary>Documented tank constraints</summary>
      <label
        >Supported formats, comma separated<input name="tank_formats" /></label
      >
      <label
        >Documented roll capacity<input
          name="tank_roll_capacity"
          type="number"
          min="1"
        /></label
      >
      <label>Constraint source<input name="tank_constraint_source" /></label>
    </details>
    <fieldset>
      <legend>Additional equipment</legend
      >{#each data.equipment as item (item.id)}<label
          ><input
            type="checkbox"
            name="equipment"
            value={item.id}
          />{item.code}</label
        >{/each}
    </fieldset>
    <label>Planned start<input type="datetime-local" name="planned_at" /></label
    >
    <details>
      <summary>Assign physical working solutions by step</summary>
      {#each Array.from({ length: data.versions.find((v) => v.id === selectedRecipe)?.content.steps.length ?? 0 }, (_, i) => i) as i (i)}
        <details>
          <summary>Step {i + 1}</summary>
          <label
            >Solution<select name={'solution_' + i}
              ><option value="">No assignment</option
              >{#each data.solutions.filter((s) => s.available) as solution (solution.lot_id)}<option
                  value={solution.lot_id}
                  >{solution.formulation_name} · {solution.remaining_quantity}
                  {solution.unit} · {solution.lot_id}</option
                >{/each}</select
            ></label
          >
          <label
            >Usage mode<select name={'mode_' + i}
              ><option value="reuse">Reusable</option><option value="one_shot"
                >One-shot entire remaining solution</option
              ></select
            ></label
          >
          <label
            >Planned working volume (mL)<input
              name={'volume_' + i}
              type="number"
              min=".000001"
              step=".000001"
            /></label
          >
          <label
            >Processing usage in the solution's documented capacity unit<input
              name={'capacity_' + i}
              type="number"
              min="0"
              step=".000001"
            /></label
          >
        </details>{/each}
    </details>
    <label
      >Planning notes<textarea name="notes"
        >{form?.values?.notes ?? ''}</textarea
      ></label
    >
    <button>Create draft batch</button>
  </form>
</details>
<ul class="record-list">
  {#each data.records.items as row (row.id)}<li>
      <a href={resolve('/chemistry/batches/[id]', { id: row.id })}>{row.code}</a
      >
      · {row.status}
    </li>{:else}<li>No development batches.</li>{/each}
</ul>
