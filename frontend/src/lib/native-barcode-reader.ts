import { barcodeKind } from '$lib/catalogue';

type Detection = { format: string; rawValue: string };

interface NativeDetector {
  detect(video: HTMLVideoElement): Promise<Detection[]>;
}

interface NativeDetectorConstructor {
  new (options: { formats: string[] }): NativeDetector;
  getSupportedFormats(): Promise<string[]>;
}

const formatLengths = new Map([
  ['ean_8', 8],
  ['ean_13', 13],
  ['upc_a', 12],
  ['itf', 14],
]);

export function scanNativeBarcodes(
  video: HTMLVideoElement,
  onDetected: (barcode: string) => void,
): (() => void) | undefined {
  const { BarcodeDetector } = globalThis as typeof globalThis & {
    BarcodeDetector?: NativeDetectorConstructor;
  };
  if (!BarcodeDetector) return;

  let stopped = false;
  let retry: ReturnType<typeof setTimeout> | undefined;
  const stop = () => {
    stopped = true;
    clearTimeout(retry);
  };

  async function scan(detector: NativeDetector) {
    try {
      const detections = await detector.detect(video);
      if (stopped) return;
      const match = detections.find(
        ({ format, rawValue }) =>
          rawValue.length === formatLengths.get(format) &&
          barcodeKind(rawValue),
      );
      if (match) {
        stop();
        onDetected(match.rawValue);
        return;
      }
      retry = setTimeout(() => void scan(detector), 100);
    } catch {
      // The portable decoder continues if the native service fails.
      stop();
    }
  }

  async function start(Detector: NativeDetectorConstructor) {
    try {
      const supported = await Detector.getSupportedFormats();
      const formats = supported.filter((format) => formatLengths.has(format));
      if (!stopped && formats.length) void scan(new Detector({ formats }));
    } catch {
      stop();
    }
  }

  void start(BarcodeDetector);
  return stop;
}
