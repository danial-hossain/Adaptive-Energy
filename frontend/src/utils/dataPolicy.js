export const UPLOAD_ROUTES = new Set(['/energy', '/battery', '/explorer']);
const RESEARCH_ROUTES = new Set(['/assistant', '/forecasting', '/adaptive']);
export function sourcePolicy(source, pathname) {
  if (pathname === '/') return 'standard';
  if (['/overview', '/data', '/about', '/docs', '/research', '/comparison', '/risk'].includes(pathname)) return 'standard';
  if (!source || source === 'none' || source === 'campus') {
    return RESEARCH_ROUTES.has(pathname) ? 'standard' : 'empty';
  }
  return UPLOAD_ROUTES.has(pathname) ? 'analysis' : 'unsupported';
}
export function validateUploadFile(file) {
  const extension = file?.name?.split('.').pop()?.toLowerCase();
  if (!['csv', 'xlsx', 'json'].includes(extension)) return 'Choose a CSV, XLSX, or JSON file.';
  if (!file.size) return 'The selected file is empty.';
  if (file.size > 10 * 1024 * 1024) return 'The file exceeds the 10 MiB limit.';
  return null;
}
