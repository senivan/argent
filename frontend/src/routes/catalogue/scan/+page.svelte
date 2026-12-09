<script lang="ts">
  import { resolve } from '$app/paths';
  import { onMount, tick } from 'svelte';
  import type { IScannerControls } from '@zxing/browser';
  import { scanNativeBarcodes } from '$lib/native-barcode-reader';
  import type { PageProps } from './$types';

  let { data, form: actionData }: PageProps = $props();
  let barcodeInput: HTMLInputElement;
  let form: HTMLFormElement;
  let video: HTMLVideoElement;
  let ready = $state(false);
  let phase = $state<'idle' | 'permission' | 'preview' | 'scanning'>('idle');
  let cameraError = $state('');
  let permissionTimedOut = $state(false);
  let controls: IScannerControls | undefined;
  let stopNativeScan: (() => void) | undefined;
  let stream: MediaStream | undefined;
  let startupTimer: ReturnType<typeof setTimeout> | undefined;
  let session = 0;

  function stopCamera() {
    ++session;
    clearTimeout(startupTimer);
    stopNativeScan?.();
    stopNativeScan = undefined;
    controls?.stop();
    controls = undefined;
    stream?.getTracks().forEach((track) => track.stop());
    stream = undefined;
    if (video) video.srcObject = null;
    phase = 'idle';
  }

  function watchStartup(stage: 'permission' | 'preview') {
    clearTimeout(startupTimer);
    phase = stage;
    startupTimer = setTimeout(() => {
      stopCamera();
      permissionTimedOut = stage === 'permission';
      cameraError = permissionTimedOut
        ? 'The browser did not answer the camera request.'
        : 'The camera preview took too long to start. Try again or enter the barcode manually.';
    }, 15_000);
  }

  function cameraErrorMessage(error: unknown): string {
    const name = error instanceof DOMException ? error.name : '';
    switch (name) {
      case 'NotAllowedError':
      case 'SecurityError':
        return 'Camera permission was blocked. Allow camera access for this site and for your browser in system settings, then try again.';
      case 'NotFoundError':
      case 'OverconstrainedError':
        return 'No available camera was found. Connect or enable a camera and try again.';
      case 'NotReadableError':
      case 'AbortError':
        return 'The camera could not be read. Close other apps using it and try again.';
      default:
        return 'The browser could not open the camera. Try again or enter the barcode manually.';
    }
  }

  async function startCamera() {
    if (!window.isSecureContext) {
      cameraError =
        'Open Argent on this laptop at 127.0.0.1 or use a trusted HTTPS address to access the camera.';
      return;
    }
    const media = navigator.mediaDevices;
    if (!media?.getUserMedia) {
      cameraError =
        'Camera access is unavailable in this browser. Enter the barcode manually below.';
      return;
    }

    const current = ++session;
    cameraError = '';
    permissionTimedOut = false;
    watchStartup('permission');
    try {
      let opened: MediaStream;
      try {
        opened = await media.getUserMedia({
          audio: false,
          video: {
            facingMode: { ideal: 'environment' },
            width: { ideal: 1920 },
          },
        });
      } catch (error) {
        if (session !== current) return;
        if (
          !(error instanceof DOMException) ||
          !['OverconstrainedError', 'NotFoundError'].includes(error.name)
        )
          throw error;
        opened = await media.getUserMedia({ audio: false, video: true });
      }
      if (session !== current) {
        opened.getTracks().forEach((track) => track.stop());
        return;
      }
      stream = opened;
      watchStartup('preview');
      await tick();
      if (session !== current) return;
      video.srcObject = opened;
      const submitBarcode = (value: string) => {
        if (session !== current) return;
        stopCamera();
        barcodeInput.value = value;
        form.requestSubmit();
      };
      const [{ RetailBarcodeReader, isDecodeMiss, retailBarcode }] =
        await Promise.all([import('$lib/retail-barcode-reader'), video.play()]);
      if (session !== current) return;
      if (!video.videoWidth || !video.videoHeight)
        throw new Error('Camera frame has no dimensions.');
      const scanner = new RetailBarcodeReader();
      let missedFrames = 0;
      const started = await scanner.decodeFromVideoElement(
        video,
        (result, error, readerControls) => {
          if (session !== current) return;
          if (!result) {
            if (error && !isDecodeMiss(error)) {
              controls = readerControls;
              stopCamera();
              cameraError =
                'Barcode decoding stopped. Restart the camera or enter the barcode manually.';
            } else if (++missedFrames === 2) {
              // Try each orientation before starting the native service.
              stopNativeScan = scanNativeBarcodes(video, submitBarcode);
            }
            return;
          }
          const detected = retailBarcode(result);
          if (!detected) return;
          controls = readerControls;
          submitBarcode(detected);
        },
      );
      if (session === current) {
        clearTimeout(startupTimer);
        controls = started;
        phase = 'scanning';
      } else {
        started.stop();
      }
    } catch (error) {
      if (session !== current) return;
      cameraError = stream
        ? 'The camera opened. The preview could not start. Try again or enter the barcode manually.'
        : cameraErrorMessage(error);
      stopCamera();
    }
  }

  onMount(() => {
    ready = true;
    return stopCamera;
  });

  const associationQuery = $derived(
    new URLSearchParams({ barcode: data.barcode }).toString(),
  );
  const suggestedProductQuery = $derived(
    new URLSearchParams({
      barcode: data.barcode,
      name: data.suggestion?.name ?? '',
      brand: data.suggestion?.brand ?? '',
    }).toString(),
  );
</script>

<svelte:head><title>Scan barcode | Argent</title></svelte:head>

<h1>Scan barcode</h1>
<section class="catalogue-panel editor">
  <video
    bind:this={video}
    hidden={phase === 'idle' || phase === 'permission'}
    autoplay
    playsinline
    muted
    aria-label="Barcode camera preview"
  ></video>
  <div>
    {#if phase !== 'idle'}
      <button type="button" class="secondary" onclick={stopCamera}
        >Stop camera</button
      >
    {:else}
      <button type="button" onclick={startCamera} disabled={!ready}
        >Start camera</button
      >
    {/if}
  </div>
  {#if phase !== 'idle'}
    <p role="status">
      {#if phase === 'permission'}
        Waiting for the browser to grant camera access…
      {:else if phase === 'preview'}
        Camera access granted. Starting preview…
      {:else}
        Keep the whole barcode and its white margins in view. Move it closer
        until the bars fill more of the preview while staying sharp.
      {/if}
    </p>
  {/if}
  {#if cameraError}<p class="notice error-notice" role="alert">
      {cameraError}
    </p>{/if}
  {#if phase === 'permission' || permissionTimedOut}
    <p>
      If no prompt appears, open the site controls next to the address. In Arc,
      choose <strong>All Site Settings</strong>. Set <strong>Camera</strong> to
      <strong>Allow</strong> for this site, then reload the page.
    </p>
  {/if}
  <noscript
    ><p>
      Enable JavaScript for camera access, or enter the barcode manually below.
    </p></noscript
  >

  <form bind:this={form} method="GET" onsubmit={stopCamera} class="form-grid">
    {#if data.target.order}
      <input type="hidden" name="order" value={data.target.order} />
    {:else if data.target.stock}
      <input type="hidden" name="target" value="stock" />
    {:else if data.target.chemistry || data.target.chemicalStock}
      <input
        type="hidden"
        name="target"
        value={data.target.chemicalStock ? 'chemistry-stock' : 'chemistry'}
      />
    {:else if data.target.film}
      <input type="hidden" name="target" value="film" />
      {#if data.target.camera}<input
          type="hidden"
          name="camera"
          value={data.target.camera}
        />{/if}
    {/if}
    <label>
      <span>Enter barcode manually</span>
      <input
        bind:this={barcodeInput}
        name="barcode"
        value={data.barcode}
        inputmode="numeric"
        autocomplete="off"
        maxlength="14"
        required
      />
    </label>
    <div><button type="submit">Look up barcode</button></div>
  </form>
  {#if data.error}<p class="notice error-notice" role="alert">
      {data.error}
    </p>{/if}
</section>

{#if data.unresolved}
  <section class="catalogue-panel editor">
    {#if data.suggestion}
      <h2>Suggested product</h2>
      <div>
        <strong>{data.suggestion.name}</strong>
        <p class="record-meta">
          {#if data.suggestion.film}
            <span>ISO {data.suggestion.film.nominal_iso}</span>
            <span>{data.suggestion.film.nominal_process}</span>
            <span>SKU {data.suggestion.film.manufacturer_sku}</span>
          {:else if data.suggestion.brand}
            <span>{data.suggestion.brand}</span>
          {/if}
          <span>{data.barcode}</span>
        </p>
      </div>
      <p>
        <a href={data.suggestion.source_url} rel="external noreferrer"
          >{data.suggestion.source_name} listing</a
        >
        {#if data.suggestion.film}
          · <a
            href={data.suggestion.film.technical_documentation_url}
            rel="external noreferrer">Film datasheet</a
          >
        {/if}
      </p>
      {#if data.suggestion.film}
        <form method="POST" action={`?/importReference&${associationQuery}`}>
          <input type="hidden" name="barcode" value={data.barcode} />
          <button type="submit">Add to catalogue</button>
        </form>
        <p>
          Argent reuses a matching manufacturer, film stock or product SKU when
          available.
        </p>
      {:else}
        <div>
          <a
            class="action"
            href={resolve(
              `/catalogue/[resource]/[id]?${suggestedProductQuery}`,
              { resource: 'products', id: 'new' },
            )}>Use suggested name</a
          >
        </div>
      {/if}
      {#if actionData?.importError}
        <p class="notice error-notice" role="alert">{actionData.importError}</p>
      {/if}
    {:else}
      <h2>No product found</h2>
      <p>
        Barcode <strong>{data.barcode}</strong> is ready to associate with a product.
      </p>
    {/if}
    <div class="inline-actions">
      <a
        class="action"
        href={resolve(`/catalogue/[resource]?${associationQuery}`, {
          resource: 'products',
        })}>Choose existing product</a
      >
      <a
        class="action secondary"
        href={resolve(`/catalogue/[resource]/[id]?${associationQuery}`, {
          resource: 'products',
          id: 'new',
        })}>Create new product</a
      >
    </div>
  </section>
{/if}
