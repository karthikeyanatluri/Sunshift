// Stable page routes, without full document reloads or in-page anchor collisions.
export const PAGE_PATHS = Object.freeze({
  'Overview':'overview','Forecast':'forecast','Energy plan':'energy-plan','Buildings':'buildings',
  'Sandbox':'sandbox','Alerts':'alerts','Daily summary':'daily-summary','Setup':'setup'
});
export function pageFromLocation(location) {
  const raw=location.hash?.startsWith('#/')?location.hash.slice(2):location.pathname?.replace(/^\/+|\/+$/g,'');
  return Object.keys(PAGE_PATHS).find(page=>PAGE_PATHS[page]===raw)||'Setup';
}
export function pageUrl(page) {
  if(!Object.prototype.hasOwnProperty.call(PAGE_PATHS,page))throw new Error('Unknown page');
  const base=(typeof import.meta!=='undefined'&&import.meta.env?.BASE_URL)||'/';
  return base+'#/'+PAGE_PATHS[page];
}
