<script lang="ts">
  let {
    entries,
  }: {
    entries: Array<{
      id: string;
      datetime: string;
      when: string;
      title: string;
      detail?: string;
    }>;
  } = $props();
</script>

<ol class="timeline">
  {#each entries as item (item.id)}
    <li>
      <time class="technical muted" datetime={item.datetime}>{item.when}</time>
      <div>{item.title}</div>
      {#if item.detail}<small>{item.detail}</small>{/if}
    </li>
  {/each}
</ol>
