<script lang="ts">
  import { dev } from '$app/environment';
  import { resolve } from '$app/paths';
  import { page } from '$app/state';
  import {
    Barcode,
    Boxes,
    ChevronRight,
    ClipboardList,
    Film,
    FlaskConical,
    LayoutGrid,
    LibraryBig,
    PanelLeftClose,
    PanelLeftOpen,
  } from '@lucide/svelte';
  import { onMount, type Snippet } from 'svelte';
  import { resources, type Resource } from '$lib/catalogue';
  import Button from './Button.svelte';
  import { applyTheme, readTheme, saveTheme, type Theme } from './theme';

  let { children }: { children: Snippet } = $props();
  let railOverride = $state<boolean | null>(null);
  let compact = $state(false);
  let rail = $derived(railOverride ?? compact);
  let theme = $state<Theme>('system');
  let systemDark = $state(false);

  onMount(() => {
    theme = readTheme();
    const color = matchMedia('(prefers-color-scheme: dark)');
    const viewport = matchMedia('(max-width: 63.999rem)');
    function syncTheme() {
      systemDark = color.matches;
      applyTheme(theme, systemDark);
    }
    function syncViewport() {
      compact = viewport.matches;
    }
    syncTheme();
    syncViewport();
    color.addEventListener('change', syncTheme);
    viewport.addEventListener('change', syncViewport);
    return () => {
      color.removeEventListener('change', syncTheme);
      viewport.removeEventListener('change', syncViewport);
    };
  });

  function changeTheme(event: Event & { currentTarget: HTMLSelectElement }) {
    theme = event.currentTarget.value as Theme;
    applyTheme(theme, systemDark);
    saveTheme(theme);
  }

  const overview = {
    label: 'Overview',
    short: 'Overview',
    href: resolve('/'),
    path: '/',
    icon: LayoutGrid,
  };
  const materials = [
    {
      label: 'Catalogue',
      short: 'Catalogue',
      href: resolve('/catalogue/[resource]', { resource: 'products' }),
      path: '/catalogue',
      icon: LibraryBig,
    },
    {
      label: 'Procurement',
      short: 'Orders',
      href: resolve('/procurement'),
      path: '/procurement',
      icon: ClipboardList,
    },
    {
      label: 'Inventory',
      short: 'Stock',
      href: resolve('/inventory'),
      path: '/inventory',
      icon: Boxes,
    },
    {
      label: 'Chemistry',
      short: 'Chemistry',
      href: resolve('/chemistry'),
      path: '/chemistry',
      icon: FlaskConical,
    },
  ];
  const film = {
    label: 'Film laboratory',
    short: 'Film',
    href: resolve('/film'),
    path: '/film',
    icon: Film,
  };
  const scan = {
    label: 'Scan barcode',
    short: 'Scan',
    href: resolve('/catalogue/scan'),
    path: '/catalogue/scan',
    icon: Barcode,
  };
  const showcase = {
    label: 'Component showcase',
    short: 'Showcase',
    href: resolve('/design'),
    path: '/design',
    icon: FlaskConical,
  };
  const route = $derived(page.route.id ?? '');
  const section = $derived(
    route === scan.path
      ? scan
      : (materials.find((item) => route.startsWith(item.path)) ??
          (route.startsWith(film.path)
            ? film
            : route === showcase.path
              ? showcase
              : overview)),
  );
  const catalogueLabel = $derived(
    resources[page.params.resource as Resource]?.label,
  );
  const subsection = $derived(
    catalogueLabel ??
      (
        {
          '/procurement/new': 'New order',
          '/procurement/expenditure': 'Expenditure',
          '/procurement/[id]': 'Order details',
          '/inventory/locations': 'Storage locations',
          '/inventory/movements': 'Movement history',
          '/inventory/register': 'Register stock',
          '/inventory/move': 'Move stock',
        } as Record<string, string>
      )[route],
  );
</script>

{#snippet navLink(item: typeof overview, mobile = false)}
  {@const Icon = item.icon}
  <!-- eslint-disable svelte/no-navigation-without-resolve -- links are resolved at definition -->
  <a
    href={item.href}
    aria-current={section === item
      ? page.url.pathname === item.href
        ? 'page'
        : 'location'
      : undefined}
    aria-label={item.label}
    title={item.label}
    class:scan-link={item === scan}
  >
    <Icon size={mobile ? 20 : 18} aria-hidden="true" />
    <span>{mobile ? item.short : item.label}</span>
  </a>
  <!-- eslint-enable svelte/no-navigation-without-resolve -->
{/snippet}

<a class="skip-link" href="#workspace-main">Skip to main content</a>
<div class="workspace" class:rail>
  <aside class="workspace-sidebar" id="workspace-sidebar">
    <a class="wordmark" href={resolve('/')} aria-label="Argent overview"
      >ARGENT</a
    >
    <nav class="desktop-nav" aria-label="Main navigation">
      <div class="nav-group">
        <span class="nav-caption">Workspace</span>
        {@render navLink(overview)}
      </div>
      <div class="nav-group">
        <span class="nav-caption">Materials</span>
        {#each materials as item (item.path)}
          {@render navLink(item)}
        {/each}
      </div>
      <div class="nav-group">
        <span class="nav-caption">Photography</span>
        {@render navLink(film)}
      </div>
      <div class="nav-group nav-tools">
        {@render navLink(scan)}
        {#if dev}{@render navLink(showcase)}{/if}
      </div>
    </nav>
  </aside>
  <header class="workspace-header">
    <div class="header-context">
      <div class="sidebar-toggle">
        <Button
          variant="quiet"
          icon
          aria-label={rail ? 'Expand navigation' : 'Collapse navigation'}
          aria-expanded={!rail}
          aria-controls="workspace-sidebar"
          onclick={() => (railOverride = !rail)}
        >
          {#if rail}<PanelLeftOpen size={18} />{:else}<PanelLeftClose
              size={18}
            />{/if}
        </Button>
      </div>
      <a
        class="wordmark mobile-wordmark"
        href={resolve('/')}
        aria-label="Argent overview">ARGENT</a
      >
      <nav class="breadcrumbs" aria-label="Breadcrumb">
        <ol>
          {#if subsection}
            <!-- eslint-disable-next-line svelte/no-navigation-without-resolve -- section links are resolved at definition -->
            <li><a href={section.href}>{section.label}</a></li>
            <li>
              <ChevronRight size={14} aria-hidden="true" /><span
                aria-current="location">{subsection}</span
              >
            </li>
          {:else}
            <li><span aria-current="location">{section.label}</span></li>
          {/if}
        </ol>
      </nav>
    </div>
    <div class="theme-control">
      <label for="workspace-theme">Theme</label>
      <select id="workspace-theme" value={theme} onchange={changeTheme}>
        <option value="system">System</option>
        <option value="archive">Archive</option>
        <option value="instrument">Instrument</option>
      </select>
    </div>
  </header>
  <main class="workspace-main" id="workspace-main" tabindex="-1">
    {@render children()}
  </main>
  <nav class="mobile-nav" aria-label="Main navigation">
    {@render navLink(overview, true)}
    {@render navLink(materials[0], true)}
    {@render navLink(scan, true)}
    {@render navLink(materials[1], true)}
    {@render navLink(materials[2], true)}
    {@render navLink(film, true)}
  </nav>
</div>
