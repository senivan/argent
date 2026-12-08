import { BrowserMultiFormatReader } from '@zxing/browser';
import {
  BarcodeFormat,
  ChecksumException,
  DecodeHintType,
  FormatException,
  NotFoundException,
} from '@zxing/library';
import type { Result } from '@zxing/library';
import { barcodeKind } from '$lib/catalogue';

const hints = new Map<DecodeHintType, BarcodeFormat[] | number[] | boolean>([
  [DecodeHintType.TRY_HARDER, true],
  [DecodeHintType.ALLOWED_LENGTHS, [14]],
  [
    DecodeHintType.POSSIBLE_FORMATS,
    [
      BarcodeFormat.EAN_8,
      BarcodeFormat.EAN_13,
      BarcodeFormat.UPC_A,
      BarcodeFormat.ITF,
    ],
  ],
]);

export class RetailBarcodeReader extends BrowserMultiFormatReader {
  private readonly rotated = document.createElement('canvas');
  private readonly context = this.rotated.getContext('2d', {
    willReadFrequently: true,
  });
  private rotateNextFrame = false;

  constructor() {
    super(hints, {
      delayBetweenScanAttempts: 100,
      delayBetweenScanSuccess: 100,
    });
  }

  override decodeFromCanvas(frame: HTMLCanvasElement) {
    const rotate = this.rotateNextFrame;
    this.rotateNextFrame = !rotate;
    if (!rotate || !this.context) return super.decodeFromCanvas(frame);

    // Alternate orientations so vertical labels work without decoding each frame twice.
    if (
      this.rotated.width !== frame.height ||
      this.rotated.height !== frame.width
    ) {
      this.rotated.width = frame.height;
      this.rotated.height = frame.width;
    }
    this.context.setTransform(0, 1, -1, 0, frame.height, 0);
    this.context.drawImage(frame, 0, 0);
    return super.decodeFromCanvas(this.rotated);
  }
}

export function isDecodeMiss(error: unknown): boolean {
  return (
    error instanceof NotFoundException ||
    error instanceof ChecksumException ||
    error instanceof FormatException
  );
}

export function retailBarcode(result: Result): string | undefined {
  const value = result.getText();
  if (!barcodeKind(value)) return;
  if (result.getBarcodeFormat() === BarcodeFormat.ITF && value.length !== 14)
    return;
  return value;
}
