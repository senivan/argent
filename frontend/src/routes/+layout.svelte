<script lang="ts">
  import '@fontsource/ibm-plex-sans/latin-400.css';
  import '@fontsource/ibm-plex-sans/latin-ext-400.css';
  import '@fontsource/ibm-plex-sans/cyrillic-400.css';
  import '@fontsource/ibm-plex-sans/latin-500.css';
  import '@fontsource/ibm-plex-sans/latin-ext-500.css';
  import '@fontsource/ibm-plex-sans/cyrillic-500.css';
  import '@fontsource/ibm-plex-sans/latin-600.css';
  import '@fontsource/ibm-plex-sans/latin-ext-600.css';
  import '@fontsource/ibm-plex-sans/cyrillic-600.css';
  import '@fontsource/ibm-plex-mono/latin-400.css';
  import '@fontsource/ibm-plex-mono/latin-500.css';
  import '@fontsource/ibm-plex-serif/latin-400.css';
  import AppShell from '$lib/ui/AppShell.svelte';
  import '../app.css';
  import type { LayoutProps } from './$types';

  let { children }: LayoutProps = $props();
</script>

<AppShell>
  {@render children()}
</AppShell>
