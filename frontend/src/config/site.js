export const DEMO_VIDEO_URL = 'https://example.invalid/adaptive-energy-brain-demo-video';

export function hasDemoVideo() {
  return DEMO_VIDEO_URL && !new URL(DEMO_VIDEO_URL).hostname.endsWith('.invalid');
}
