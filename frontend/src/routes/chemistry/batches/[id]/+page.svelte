<script lang="ts">
  import { onMount } from 'svelte';
  import { resolve } from '$app/paths';
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import SectionHeader from '$lib/ui/SectionHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { data, form }: PageProps = $props();
  let now = $state(0);
  onMount(() => {
    now = Date.now();
    const id = setInterval(() => (now = Date.now()), 500);
    return () => clearInterval(id);
  });
  const finished = $derived(
    ['completed', 'aborted', 'failed'].includes(data.batch.status),
  );
  function seconds(at: string) {
    return Math.max(0, Math.floor((now - Date.parse(at)) / 1000));
  }
</script>

<svelte:head><title>{data.batch.code} | Argent</title></svelte:head>
<PageHeader
  title={data.batch.code}
  description={data.batch.recipe.name + ' · ' + data.batch.status}
/>
{#if form?.error}<Notice tone="danger">{form.error}</Notice>{/if}
{#if form && 'success' in form}<Notice tone="success"
    >Execution record saved.</Notice
  >{/if}
<p>
  Operator {data.batch.plan.operator} · Planned start {data.batch.plan
    .planned_at ?? 'Unknown'}
</p>
<ul class="record-list">
  {#each data.batch.plan.roll_ids as id (id)}<li>
      <a href={resolve('/film/[id]', { id })}>Participating roll {id}</a>
    </li>{/each}
</ul>
<SectionHeader title="Process timeline" />
<ol class="record-list">
  {#each data.batch.recipe.steps as step, i (i)}
    {@const start = data.batch.events.find(
      (e) => e.action === 'step_start' && e.step === i,
    )}
    {@const end = data.batch.events.find(
      (e) => e.action === 'step_end' && e.step === i,
    )}
    <li>
      <strong>{step.name}</strong>
      <p>
        Target {step.duration_seconds ?? 'Unknown'} seconds · {step.temperature_c ??
          'Unknown'} °C
      </p>
      {#if start}<p class="timer" aria-label="Elapsed step time">
          {end
            ? Math.round((Date.parse(end.at) - Date.parse(start.at)) / 1000)
            : seconds(start.at)} s
        </p>
        <p>
          {end ? 'Step recorded complete' : 'Step running'} · Started {start.at}
        </p>
        {#if !end && step.agitation?.interval_seconds}<p role="status">
            Next agitation reminder in {Number(
              step.agitation.interval_seconds,
            ) -
              (seconds(start.at) % Number(step.agitation.interval_seconds))} s
          </p>{/if}{/if}
      {#if step.agitation?.instructions}<p>
          {step.agitation.instructions}
        </p>{/if}
      {#if step.transition}<p>{step.transition}</p>{/if}
    </li>{/each}
</ol>
{#if !finished}
  <SectionHeader title="Record execution" />
  <form method="POST" class="editor">
    <input
      type="hidden"
      name="request_id"
      value={form?.values?.request_id ?? data.requestId}
    />
    <label
      >Operation<select name="action"
        ><option value="plan">Confirm planning</option><option value="start"
          >Start batch</option
        ><option value="step_start">Start step and record solution use</option
        ><option value="step_end">Complete step</option><option
          value="observation">Record observation</option
        ><option value="complete">Finalise batch</option><option value="abort"
          >Abort batch</option
        ><option value="fail">Record failed batch</option></select
      ></label
    >
    <label
      >Step<select name="step"
        ><option value="">Whole batch</option
        >{#each data.batch.recipe.steps as step, i (i)}<option value={i}
            >{i + 1}. {step.name}</option
          >{/each}</select
      ></label
    >
    <label
      >Actual observation time, if known<input
        type="datetime-local"
        name="occurred_at"
      /></label
    >
    <label
      >Measured temperature (°C)<input
        type="number"
        step=".01"
        name="temperature_c"
      /></label
    >
    <label
      ><input type="checkbox" name="agitation" />Manual agitation performed</label
    >
    <label
      >Observations<textarea name="notes">{form?.values?.notes ?? ''}</textarea
      ></label
    >
    <label
      >Process deviations<textarea name="deviation"
        >{form?.values?.deviation ?? ''}</textarea
      ></label
    >
    <label
      >Confirmed outcome<select name="outcome"
        ><option value="">Unconfirmed</option><option value="developed"
          >Film developed</option
        ><option value="uncertain">Uncertain outcome</option><option
          value="failed">Failed processing</option
        ></select
      ></label
    >
    <label
      ><input type="checkbox" name="acknowledge_warnings" />I reviewed physical
      tank capacity, film formats, process compatibility and available
      chemistry. Unknown information remains unknown.</label
    >
    <button>Confirm execution record</button>
  </form>
{/if}
<SectionHeader title="Recorded observations" />
<ul class="record-list">
  {#each data.batch.events as event (event.id)}<li>
      <strong>{event.action}</strong> · {event.at}
      <p>{event.notes ?? ''} {event.deviation ?? ''}</p>
      {#if event.warnings}<ul>
          {#each event.warnings as warning, i (i)}<li>{warning}</li>{/each}
        </ul>{/if}
      {#if event.temperature_c}<p>
          Measured {event.temperature_c} °C
        </p>{/if}{#if event.solution_id}<a
          href={resolve('/chemistry/solutions/[id]', { id: event.solution_id })}
          >Physical solution used</a
        >{/if}{#if event.outcome}<p>Outcome {event.outcome}</p>{/if}
    </li>{:else}<li>No execution events recorded.</li>{/each}
</ul>

<style>
  .timer {
    font-family: var(--font-mono);
    font-size: 2.5rem;
    font-variant-numeric: tabular-nums;
    line-height: 1.3;
  }
</style>
