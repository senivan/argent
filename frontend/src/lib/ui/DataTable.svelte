<script lang="ts" generics="Row">
  import type { Snippet } from 'svelte';
  let {
    label,
    rows,
    columns,
    rowKey,
    cell,
    record,
  }: {
    label: string;
    rows: Row[];
    columns: Array<{ key: string; label: string; numeric?: boolean }>;
    rowKey: (row: Row) => string;
    cell: Snippet<[Row, string]>;
    record?: Snippet<[Row]>;
  } = $props();
</script>

<!-- svelte-ignore a11y_no_noninteractive_tabindex (Keyboard focus enables scrolling when the table overflows.) -->
<div
  class="ops-table"
  class:table-with-list={record}
  role="region"
  aria-label={label}
  tabindex="0"
>
  <table aria-label={label}>
    <thead>
      <tr>
        {#each columns as column (column.key)}
          <th scope="col" class:numeric={column.numeric}>{column.label}</th>
        {/each}
      </tr>
    </thead>
    <tbody>
      {#each rows as row (rowKey(row))}
        <tr>
          {#each columns as column (column.key)}
            <td class:numeric={column.numeric}
              >{@render cell(row, column.key)}</td
            >
          {/each}
        </tr>
      {/each}
    </tbody>
  </table>
</div>
{#if record}
  <ul class="record-list table-mobile" aria-label={label}>
    {#each rows as row (rowKey(row))}
      <li>{@render record(row)}</li>
    {/each}
  </ul>
{/if}
