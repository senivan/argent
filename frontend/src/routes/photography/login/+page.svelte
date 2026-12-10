<script lang="ts">
  import PageHeader from '$lib/ui/PageHeader.svelte';
  import Notice from '$lib/ui/Notice.svelte';
  import type { PageProps } from './$types';
  let { form }: PageProps = $props();
</script>

<PageHeader title="Private photographic workspace" />
<p>Enter the operator media password configured on the Argent server.</p>
{#if form?.error}<Notice tone="danger">{form.error}</Notice>{/if}
<form method="POST">
  <label
    >Media password<input
      name="password"
      type="password"
      autocomplete="current-password"
      required
    /></label
  ><button>Sign in</button>
</form>
