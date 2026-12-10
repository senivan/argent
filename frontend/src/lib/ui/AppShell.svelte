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
    Camera,
    Menu,
    Settings,
    BookOpen,
    ListOrdered,
    Beaker,
    LibraryBig,
    PanelLeftClose,
    PanelLeftOpen,
  } from '@lucide/svelte';
  import { onMount, type Snippet } from 'svelte';
  import { resourceKeys, resources, type Resource } from '$lib/catalogue';
  import Button from './Button.svelte';
  import Overlay from './Overlay.svelte';
  import { applyTheme, readTheme, saveTheme, type Theme } from './theme';

  let { children }: { children: Snippet } = $props();
  let railOverride = $state<boolean | null>(null);
  let compact = $state(false);
  let rail = $derived(railOverride ?? compact);
  let theme = $state<Theme>('system');
  let systemDark = $state(false);
  let menuOpen = $state(false);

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
  type NavItem = Omit<typeof overview, 'href'> & { href: string };
  type Module = NavItem & { children?: NavItem[] };
  function child(label: string, href: string, parent: NavItem): NavItem {
    return { ...parent, label, short: label, href, path: href.split('?')[0] };
  }
  const chemistry = materials[3];
  const photographic = {
    label: 'Contact sheets',
    short: 'Frames',
    href: resolve('/photography'),
    path: '/photography',
    icon: Camera,
  };
  const processing: Module[] = [
    {
      ...chemistry,
      children: [
        child('Chemical catalogue', resolve('/chemistry'), chemistry),
        child(
          'Chemical substances',
          resolve('/chemistry?view=substances'),
          chemistry,
        ),
        child('Chemical stock', resolve('/chemistry?view=stock'), chemistry),
        child(
          'Chemical containers',
          resolve('/chemistry?view=containers'),
          chemistry,
        ),
      ],
    },
    {
      label: 'Formulations',
      short: 'Formulations',
      href: resolve('/chemistry/formulations'),
      path: '/chemistry/formulations',
      icon: Beaker,
    },
    {
      label: 'Working solutions',
      short: 'Solutions',
      href: resolve('/chemistry/solutions'),
      path: '/chemistry/solutions',
      icon: FlaskConical,
    },
    {
      label: 'Development recipes',
      short: 'Recipes',
      href: resolve('/chemistry/recipes'),
      path: '/chemistry/recipes',
      icon: BookOpen,
    },
    {
      label: 'Development batches',
      short: 'Batches',
      href: resolve('/chemistry/batches'),
      path: '/chemistry/batches',
      icon: ListOrdered,
    },
  ];
  const groups: { label: string; items: Module[] }[] = [
    { label: 'Workspace', items: [overview] },
    {
      label: 'Materials',
      items: [
        {
          ...materials[0],
          children: resourceKeys.map((resource) =>
            child(
              resources[resource].label,
              resolve('/catalogue/[resource]', { resource }),
              materials[0],
            ),
          ),
        },
        {
          ...materials[1],
          children: [
            child('Purchase orders', resolve('/procurement'), materials[1]),
            child(
              'New purchase order',
              resolve('/procurement/new'),
              materials[1],
            ),
            child(
              'Expenditure',
              resolve('/procurement/expenditure'),
              materials[1],
            ),
          ],
        },
        {
          ...materials[2],
          children: [
            child('Stock balances', resolve('/inventory'), materials[2]),
            child(
              'Storage locations',
              resolve('/inventory/locations'),
              materials[2],
            ),
            child(
              'Movement history',
              resolve('/inventory/movements'),
              materials[2],
            ),
            child(
              'Register existing stock',
              resolve('/inventory/register'),
              materials[2],
            ),
          ],
        },
      ],
    },
    {
      label: 'Photography',
      items: [
        {
          ...film,
          children: [
            child('Film rolls', resolve('/film'), film),
            child('Refrigerator', resolve('/film?view=fridge'), film),
            child('Development queue', resolve('/film?view=queue'), film),
            ...['cameras', 'equipment', 'storage', 'projects', 'archive'].map(
              (section, i) =>
                child(
                  [
                    'Cameras',
                    'Equipment',
                    'Film containers',
                    'Projects',
                    'Negative archive',
                  ][i],
                  resolve('/film/lab/[section]', { section }),
                  film,
                ),
            ),
          ],
        },
        photographic,
      ],
    },
    { label: 'Processing', items: processing },
    {
      label: 'Settings',
      items: [
        {
          label: 'Immich integration',
          short: 'Immich',
          href: resolve('/photography/integration'),
          path: '/photography/integration',
          icon: Settings,
        },
      ],
    },
  ];
  const modules = groups.flatMap((group) => group.items);
  const route = $derived(page.route.id ?? '');
  const section = $derived(
    route === scan.path
      ? scan
      : route.startsWith('/chemistry/versions/')
        ? processing[1]
        : (modules
            .filter(
              (item) =>
                route === item.path || route.startsWith(item.path + '/'),
            )
            .sort((a, b) => b.path.length - a.path.length)[0] ??
          (route === showcase.path ? showcase : overview)),
  );
  const selected = $derived.by(() => {
    if (route.startsWith('/chemistry/versions/')) return section;
    const items = modules.flatMap((item) => item.children ?? [item]);
    return (
      items
        .filter((item) => {
          const url = new URL(item.href, page.url);
          if (
            page.url.pathname !== url.pathname &&
            !page.url.pathname.startsWith(url.pathname + '/')
          )
            return false;
          if (
            url.pathname === resolve('/') &&
            page.url.pathname !== url.pathname
          )
            return false;
          return url.searchParams.has('view')
            ? page.url.searchParams.get('view') === url.searchParams.get('view')
            : !page.url.searchParams.has('view');
        })
        .sort((a, b) => b.href.length - a.href.length)[0] ?? section
    );
  });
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

{#snippet navLink(item: NavItem, mobile = false)}
  {@const Icon = item.icon}
  <!-- eslint-disable svelte/no-navigation-without-resolve -- links are resolved at definition -->
  <a
    href={item.href}
    aria-current={(
      mobile ? section.path === item.path : selected.href === item.href
    )
      ? page.url.pathname === item.href
        ? 'page'
        : 'location'
      : undefined}
    aria-label={item.label}
    title={item.label}
    onclick={() => (menuOpen = false)}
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
      {#each groups as group (group.label)}
        <div class="nav-group">
          <span class="nav-caption">{group.label}</span>
          {#each group.items as item (item.path)}
            {#if item.children}
              {@const Icon = item.icon}
              <details class="nav-module" open={section === item}>
                <summary
                  title={item.label}
                  class:active={section === item}
                  onclick={(event) => {
                    if (rail) {
                      event.preventDefault();
                      railOverride = false;
                      event.currentTarget.parentElement?.setAttribute(
                        'open',
                        '',
                      );
                    }
                  }}
                  ><Icon size={18} aria-hidden="true" /><span>{item.label}</span
                  ></summary
                >
                <div class="nav-children">
                  {#each item.children as destination (destination.href)}{@render navLink(
                      destination,
                    )}{/each}
                </div>
              </details>
            {:else}{@render navLink(item)}{/if}
          {/each}
        </div>
      {/each}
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
      <button
        type="button"
        class="mobile-menu-button"
        aria-label="Open all navigation"
        aria-haspopup="dialog"
        onclick={() => (menuOpen = true)}
        ><Menu size={20} aria-hidden="true" /></button
      >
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

<Overlay title="All navigation" bind:open={menuOpen} drawer>
  <nav class="all-navigation" aria-label="All navigation">
    {#each groups as group (group.label)}
      <section>
        <h3>{group.label}</h3>
        {#each group.items as item (item.path)}
          {#if item.children}<h4>{item.label}</h4>
            {#each item.children as destination (destination.href)}{@render navLink(
                destination,
              )}{/each}
          {:else}{@render navLink(item)}{/if}{/each}
      </section>
    {/each}
    {@render navLink(scan)}
  </nav>
</Overlay>
