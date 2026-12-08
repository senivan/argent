<script lang="ts">
  import { decimal } from '$lib/operations';
  import type { PageProps } from './$types';

  let { data }: PageProps = $props();
</script>

<svelte:head><title>Expenditure | Argent</title></svelte:head>
<h1>Expenditure</h1>
<p>Placed orders by order date and currency, after line cancellations.</p>
<form method="GET" class="catalogue-panel filters">
  <label
    ><span>Group by</span><select name="group" value={data.group}
      ><option value="supplier">Supplier</option><option value="category"
        >Product category</option
      ><option value="month">Month</option></select
    ></label
  >
  <label
    ><span>From</span><input
      name="start"
      type="date"
      value={data.start}
    /></label
  >
  <label
    ><span>Through</span><input
      name="end"
      type="date"
      value={data.end}
    /></label
  >
  <button type="submit">Apply filters</button>
</form>
{#if data.expenses.length}
  <div class="catalogue-panel ops-table">
    <table>
      <thead
        ><tr
          ><th>Group</th><th>Currency</th><th>Goods</th>
          {#if data.group !== 'category'}<th>Shipping</th><th>Discounts</th><th
              >Other</th
            >{/if}
          <th>Total</th></tr
        ></thead
      >
      <tbody>
        {#each data.expenses as item (`${item.key}:${item.currency}`)}
          <tr
            ><th scope="row">{item.label}</th><td>{item.currency}</td><td
              >{decimal(item.goods)}</td
            >
            {#if data.group !== 'category'}<td>{decimal(item.shipping)}</td><td
                >{decimal(item.discounts)}</td
              ><td>{decimal(item.other_charges)}</td>{/if}
            <td>{decimal(item.total)}</td>
          </tr>
        {/each}
      </tbody>
    </table>
  </div>
{:else}<p class="catalogue-panel">No placed orders in this period.</p>{/if}
{#if data.group === 'category'}<p>
    Category totals include goods. Shipping and order-level charges appear in
    the supplier and month views.
  </p>{/if}
