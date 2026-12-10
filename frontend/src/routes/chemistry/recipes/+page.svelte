<script lang="ts">
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
  let left = $state('');
  let right = $state('');
  let editing = $state('');
  const template = {
    name: '',
    description: null,
    family: '',
    film_stock_ids: [],
    compatibility: null,
    exposure_index: null,
    exposure_adjustment_stops: null,
    sources: [],
    validation_status: 'operator_defined',
    validation_evidence: '',
    revision_notes: null,
    steps: [
      {
        name: '',
        operation: 'development',
        duration_seconds: null,
        temperature_c: null,
        tolerance_c: null,
        volume_ml: null,
        required_parameters: [],
        agitation: null,
        chemical_role: null,
        formulation_version_id: null,
        transition: null,
        equipment_constraints: null,
        sources: [],
        notes: null,
      },
    ],
  };
  let draft = $state(JSON.stringify(template, null, 2));
  let recipeName = $state('');
  let family = $state('');
  let evidence = $state('');
  let validation = $state('operator_defined');
  let compatibility = $state('');
  function metadata() {
    const parsed = JSON.parse(draft);
    Object.assign(parsed, {
      name: recipeName,
      family,
      validation_status: validation,
      validation_evidence: evidence,
      compatibility: compatibility || null,
    });
    draft = JSON.stringify(parsed, null, 2);
  }
  let steps = $state([
    {
      name: '',
      operation: 'development',
      duration: '',
      temperature: '',
      notes: '',
    },
  ]);
  function build() {
    const parsed = JSON.parse(draft);
    parsed.steps = steps.map((s) => ({
      name: s.name,
      operation: s.operation,
      duration_seconds: s.duration || null,
      temperature_c: s.temperature || null,
      notes: s.notes || null,
    }));
    draft = JSON.stringify(parsed, null, 2);
  }
  const print = () => window.print();
</script>

<svelte:head><title>Development recipes | Argent</title></svelte:head>
<PageHeader
  title="Development recipes"
  description="Intended processing sequences and published version history."
/>
{#if form && 'error' in form}<Notice tone="danger">{form.error}</Notice>{/if}
{#if form && 'success' in form}<Notice tone="success">Recipe saved.</Notice
  >{/if}
<form method="GET" class="form-grid">
  <label>Search<input name="q" value={data.q} /></label><button>Search</button>
</form>
<details>
  <summary>Create recipe identity</summary>
  <form method="POST">
    <input type="hidden" name="action" value="create" /><label
      >Name<input name="name" required /></label
    ><button>Create recipe</button>
  </form>
</details>
<ul class="record-list">
  {#each data.records.items as item (item.id)}<li>
      <a href={resolve(`/chemistry/recipes?id=${item.id}`)}>{item.name}</a>
    </li>{:else}<li>No matching recipes.</li>{/each}
</ul>
{#if data.recipe}
  <SectionHeader title={data.recipe.name} />
  <button type="button" onclick={print}>Print process summary</button>
  <details>
    <summary>Create or edit draft</summary>
    <p>
      Enter metadata in the typed document below. Required parameters are
      explicit. Durations use seconds, temperatures use °C and solution volumes
      use mL.
    </p>
    <div class="form-grid">
      <label>Version name<input bind:value={recipeName} /></label>
      <label
        >Processing family<input
          bind:value={family}
          placeholder="B&W negative, C-41, ECN-2, E-6 or custom"
        /></label
      >
      <label
        >Validation status<select bind:value={validation}
          >{#each ['manufacturer_documented', 'operator_defined', 'experimental', 'experimentally_validated'] as status (status)}<option
              >{status}</option
            >{/each}</select
        ></label
      >
      <label>Supporting evidence<input bind:value={evidence} /></label>
      <label>Compatibility criteria<input bind:value={compatibility} /></label>
    </div>
    <button type="button" onclick={metadata}>Apply version metadata</button>
    <label
      >Metadata and advanced step fields<textarea rows="20" bind:value={draft}
      ></textarea></label
    >
    <details>
      <summary>Structured step builder</summary>
      {#each steps as step, i (i)}<fieldset>
          <legend>Step {i + 1}</legend>
          <label>Name<input bind:value={step.name} /></label>
          <label
            >Operation<select bind:value={step.operation}
              >{#each ['pre_soak', 'development', 'stop_or_rinse', 'bleaching', 'fixing', 'washing', 'final_rinse', 'stabilisation', 'other'] as op (op)}<option
                  >{op}</option
                >{/each}</select
            ></label
          >
          <div class="form-grid">
            <label
              >Duration (seconds)<input
                type="number"
                min=".001"
                step=".001"
                bind:value={step.duration}
              /></label
            ><label
              >Target temperature (°C)<input
                bind:value={step.temperature}
              /></label
            >
          </div>
          <label>Instructions<input bind:value={step.notes} /></label>
        </fieldset>{/each}
      <button
        type="button"
        onclick={() =>
          (steps = [
            ...steps,
            {
              name: '',
              operation: 'other',
              duration: '',
              temperature: '',
              notes: '',
            },
          ])}>Append step</button
      >
      <button type="button" onclick={build}
        >Apply ordered steps to document</button
      >
    </details>
    <form method="POST">
      <input
        type="hidden"
        name="action"
        value={editing ? 'edit' : 'draft'}
      /><input type="hidden" name="recipe" value={data.recipe.id} /><input
        type="hidden"
        name="version"
        value={editing}
      /><input type="hidden" name="content" value={draft} /><button
        >Save draft</button
      >
    </form>
  </details>
  <SectionHeader title="Version comparison" />
  <div class="form-grid">
    {#each ['left', 'right'] as side (side)}<label
        >{side === 'left' ? 'Earlier version' : 'Later version'}<select
          value={side === 'left' ? left : right}
          onchange={(e) => {
            if (side === 'left') left = e.currentTarget.value;
            else right = e.currentTarget.value;
          }}
          ><option value="">Choose version</option
          >{#each data.recipe.versions as v (v.id)}<option value={v.id}
              >Version {v.revision}</option
            >{/each}</select
        ></label
      >{/each}
  </div>
  {#if left && right}<div class="comparison">
      {#each [left, right] as id (id)}<pre>{JSON.stringify(
            data.recipe.versions.find((v) => v.id === id)?.content,
            null,
            2,
          )}</pre>{/each}
    </div>{/if}
  {#each data.recipe.versions as version (version.id)}
    <section class="catalogue-panel">
      <SectionHeader
        title={'Version ' + version.revision + ' · ' + version.state}
      />
      <p>{version.content.name} · {String(version.content.family)}</p>
      <p>{String(version.content.description ?? 'Description unknown')}</p>
      <p>
        Validation — {String(version.content.validation_status)}. {String(
          version.content.validation_evidence,
        )}
      </p>
      <p>
        Compatibility — {String(version.content.compatibility ?? 'Unknown')}
      </p>
      <details>
        <summary>All parameters and source references</summary>
        <pre>{JSON.stringify(version.content, null, 2)}</pre>
      </details>
      <ol class="record-list">
        {#each version.content.steps as step, i (i)}<li>
            <strong>{step.name}</strong>
            <p>
              {step.operation} · Duration {String(
                step.duration_seconds ?? 'Unknown',
              )} s · Temperature {String(step.temperature_c ?? 'Unknown')} °C
            </p>
            <p>{String(step.notes ?? '')}</p>
          </li>{/each}
      </ol>
      {#if version.state === 'draft'}<button
          type="button"
          onclick={() => {
            draft = JSON.stringify(version.content, null, 2);
            editing = version.id;
          }}>Load draft into editor</button
        >{/if}
      <form method="POST">
        <input type="hidden" name="action" value="clone" /><input
          type="hidden"
          name="version"
          value={version.id}
        /><button>Copy to new draft</button>
      </form>
      <form method="POST">
        <input type="hidden" name="action" value="state" /><input
          type="hidden"
          name="version"
          value={version.id}
        /><label
          >Lifecycle<select name="state"
            ><option value="published">Publish</option><option
              value="superseded">Supersede</option
            ><option value="retired">Retire</option></select
          ></label
        ><button>Confirm state change</button>
      </form>
    </section>
  {/each}
{/if}

<style>
  pre {
    white-space: pre-wrap;
    overflow-wrap: anywhere;
    font-size: 0.8rem;
  }
  .comparison {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 1rem;
  }
  @media (max-width: 600px) {
    .comparison {
      grid-template-columns: 1fr;
    }
  }
  @media print {
    form,
    button,
    details {
      display: none;
    }
    section {
      break-inside: avoid;
    }
  }
</style>
